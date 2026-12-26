from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from pathlib import Path
from tempfile import TemporaryDirectory
from .models import Department, Profile, Ticket, TicketCategory, TicketMessage, TicketPriority, TicketStatus


class SupportDeskFlowTests(TestCase):
    def setUp(self):
        from django.conf import settings
        directory=TemporaryDirectory(prefix='supportdesk-test-',dir=Path(settings.PROJECT_DIR))
        self.addCleanup(directory.cleanup)
        self.enterContext(self.settings(MEDIA_ROOT=directory.name))
        self.customer = get_user_model().objects.create_user('customer@example.com', password='ChangeMe123!', email='customer@example.com')
        self.agent = get_user_model().objects.create_user('agent@example.com', password='ChangeMe123!', email='agent@example.com')
        self.admin = get_user_model().objects.create_user('admin@example.com', password='ChangeMe123!', email='admin@example.com')
        Profile.objects.filter(user=self.customer).update(role='customer')
        Profile.objects.filter(user=self.agent).update(role='agent')
        Profile.objects.filter(user=self.admin).update(role='admin')
        self.category = TicketCategory.objects.create(name='Technical')
        self.department = Department.objects.create(name='Support')
        self.medium_priority = TicketPriority.objects.create(name='Medium', slug='medium', sort_order=2)
        self.priority = TicketPriority.objects.create(name='Urgent', slug='urgent', sort_order=1)
        self.statuses = {s.slug:s for s in TicketStatus.objects.all()}
        self.statuses['new'] = self.statuses.get('pending') or TicketStatus.objects.create(name='New',slug='new')
        self.statuses['open'] = self.statuses.get('ongoing') or TicketStatus.objects.create(name='Open',slug='open')

    def test_customer_can_create_ticket_with_attachment_and_agent_can_reply(self):
        self.client.force_login(self.customer)
        response = self.client.post('/supportdesk/tickets/new/', {'subject':'Cannot log in','description':'The sign-in form rejects my password.','category':self.category.pk,'priority':self.priority.pk,'department':self.department.pk,'attachments':SimpleUploadedFile('error.txt', b'log')})
        self.assertEqual(response.status_code, 302)
        ticket = Ticket.objects.get()
        self.assertEqual(ticket.customer, self.customer)
        self.assertEqual(ticket.status.slug, 'pending')
        self.assertEqual(ticket.priority, self.medium_priority)
        self.assertIsNone(ticket.department)
        self.assertEqual(ticket.messages.count(), 1)
        attachment=ticket.messages.get().attachments.get()
        attachment_url=f'/supportdesk/attachments/{attachment.pk}/'
        response=self.client.get(attachment_url)
        self.assertEqual(b''.join(response.streaming_content),b'log')
        response.close()
        self.assertEqual(self.client.get(attachment.file.url).status_code,404)
        self.client.logout()
        self.assertEqual(self.client.get(attachment_url).status_code,302)
        self.client.force_login(self.agent)
        response = self.client.post(f'/supportdesk/tickets/{ticket.pk}/reply/', {'body':'I am investigating this now.'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ticket.messages.count(), 2)
        self.assertTrue(ticket.customer.support_notifications.exists())

    def test_customer_cannot_view_another_customers_ticket(self):
        other = get_user_model().objects.create_user('other@example.com', password='ChangeMe123!')
        ticket = Ticket.objects.create(subject='Private', description='secret', customer=other, category=self.category, priority=self.priority, status=self.statuses['new'])
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(f'/supportdesk/tickets/{ticket.pk}/').status_code, 404)
        self.assertEqual(self.client.post(f'/supportdesk/tickets/{ticket.pk}/reply/',{'body':'No access'}).status_code,404)
        self.assertNotContains(self.client.get('/supportdesk/tickets/'),'Private')
        for page in ('reports/','admin-area/','notifications/'):
            self.assertEqual(self.client.get('/supportdesk/'+page).status_code,403)
        self.assertEqual(self.client.get('/supportdesk/profile/').status_code,200)
        self.client.force_login(self.agent)
        self.assertContains(self.client.get('/supportdesk/tickets/'),'Private')

    def test_only_first_public_staff_reply_starts_ticket_and_done_is_read_only(self):
        ticket = Ticket.objects.create(subject='Workflow', description='Issue', customer=self.customer, category=self.category, priority=self.priority, status=self.statuses['new'])
        path=f'/supportdesk/tickets/{ticket.pk}/'
        pending=self.statuses['new']; done=TicketStatus.objects.get(slug='done') if 'done' in self.statuses else TicketStatus.objects.create(name='Done',slug='done',is_closed=True)
        self.client.force_login(self.agent)
        self.assertEqual(self.client.post(path+'update/',{'status':done.pk}).status_code,409)
        self.client.post(path+'reply/',{'body':'Staff only','is_internal':'on'})
        ticket.refresh_from_db(); self.assertEqual(ticket.status.slug,'pending')
        self.client.force_login(self.customer)
        self.assertNotContains(self.client.get(path),'Staff only')
        self.client.post(path+'reply/',{'body':'More detail'})
        ticket.refresh_from_db(); self.assertEqual(ticket.status.slug,'pending')
        self.client.force_login(self.agent)
        self.assertEqual(self.client.post(path+'reply/',{'body':'We are helping'}).status_code,302)
        ticket.refresh_from_db(); self.assertEqual(ticket.status.slug,'ongoing'); self.assertIsNotNone(ticket.first_response_at)
        self.assertEqual(self.client.post(path+'update/',{'status':pending.pk}).status_code,409)
        self.assertEqual(self.client.post(path+'update/',{'status':done.pk}).status_code,302)
        ticket.refresh_from_db(); self.assertEqual(ticket.status.slug,'done')
        count=ticket.messages.count()
        for user in (self.agent,self.admin,self.customer):
            self.client.force_login(user)
            self.assertContains(self.client.get(path),'read-only')
            self.assertEqual(self.client.post(path+'reply/',{'body':'Too late'}).status_code,409)
            self.assertIn(self.client.post(path+'update/',{'status':pending.pk}).status_code,(403,409))
            for action in ('rate/','reopen/'):
                self.assertEqual(self.client.post(path+action).status_code,404)
        self.assertEqual(ticket.messages.count(),count)

    def test_admin_manages_accounts_and_agent_cannot(self):
        url='/supportdesk/admin-area/accounts/'
        data={'username':'new-agent','email':'new@example.com','role':'agent','password1':'Vast-Maple-63-plains','password2':'Vast-Maple-63-plains'}
        self.client.force_login(self.agent)
        self.assertEqual(self.client.post(url,data).status_code,403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(url,data).status_code,302)
        user=get_user_model().objects.get(username='new-agent')
        self.assertEqual(user.support_profile.role,'agent')
        from django.test import Client
        new_user=Client()
        self.assertTrue(new_user.login(username='new-agent',password=data['password1']))
        self.assertTrue(user.support_profile.must_change_password)
        self.assertEqual(self.client.post(f'{url}{user.pk}/deactivate/').status_code,302)
        user.refresh_from_db(); self.assertFalse(user.is_active)
        self.assertFalse(new_user.login(username='new-agent',password=data['password1']))
        self.assertEqual(self.client.post(f'{url}{user.pk}/reactivate/').status_code,302)
        user.refresh_from_db(); self.assertTrue(user.is_active)
        self.assertRedirects(new_user.get('/supportdesk/tickets/'),'/supportdesk/login/?next=/supportdesk/tickets/')
        self.assertEqual(self.client.post(f'{url}{self.admin.pk}/deactivate/').status_code,403)

    def test_staff_reports_support_filters_and_csv_export(self):
        Ticket.objects.create(subject='Report item', description='data', customer=self.customer, assigned_agent=self.agent, category=self.category, priority=self.priority, status=self.statuses['open'])
        self.client.force_login(self.agent)
        self.assertEqual(self.client.get('/supportdesk/reports/').status_code, 200)
        export = self.client.get('/supportdesk/reports/?export=csv')
        self.assertEqual(export.status_code, 200)
        self.assertIn('Report item', export.content.decode())

    def test_staff_routing_fields_can_change_only_while_active(self):
        ticket = Ticket.objects.create(subject='Route me', description='Issue', customer=self.customer, category=self.category, priority=self.priority, status=self.statuses['new'])
        url = f'/supportdesk/tickets/{ticket.pk}/routing/'
        routing = {'assigned_agent':self.agent.pk,'category':self.category.pk,'department':self.department.pk,'priority':self.priority.pk}
        self.client.force_login(self.customer)
        self.assertEqual(self.client.post(url,routing).status_code,403)
        self.client.force_login(self.agent)
        self.assertEqual(self.client.post(url,dict(routing,assigned_agent=self.customer.pk)).status_code,422)
        self.assertEqual(self.client.post(url,routing).status_code,302)
        ticket.refresh_from_db()
        self.assertEqual((ticket.assigned_agent,ticket.department,ticket.status.slug),(self.agent,self.department,'pending'))
        Ticket.objects.filter(pk=ticket.pk).update(status=self.statuses['done'])
        self.assertEqual(self.client.post(url,dict(routing,assigned_agent='')).status_code,409)

    def test_admin_can_create_category_from_admin_console(self):
        self.client.force_login(self.admin)
        response = self.client.post('/supportdesk/admin-area/?edit=category', {'name':'Returns', 'description':'Return requests', 'active':'on'})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(TicketCategory.objects.filter(name='Returns').exists())

    def test_seeded_password_change_flag_redirects_until_password_changes(self):
        Profile.objects.filter(user=self.customer).update(must_change_password=True)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get('/supportdesk/dashboard/').status_code, 302)
        self.assertEqual(self.client.post('/supportdesk/password/change/', {'old_password':'ChangeMe123!', 'new_password1':'Xy7!qR9#pL2@vN','new_password2':'Xy7!qR9#pL2@vN'}).status_code, 302)
        self.assertFalse(Profile.objects.get(user=self.customer).must_change_password)

    def test_guest_can_open_and_submit_ticket_without_signing_in(self):
        landing = self.client.get('/supportdesk/')
        self.assertContains(landing, 'Submit a ticket')
        self.assertContains(landing, 'href="/supportdesk/submit/"')
        self.assertContains(self.client.get('/supportdesk/submit/'), 'Your name')
        response = self.client.post('/supportdesk/submit/', {
            'requester_name': 'Guest Customer',
            'requester_email': 'guest@example.com',
            'requester_phone': '555-0100',
            'subject': 'Guest issue',
            'description': 'I need help without an account.',
            'category': self.category.pk,
        })
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'supportdesk/ticket_submitted.html')
        self.assertContains(response, 'Sign in')
        self.assertContains(response, 'Ticket submitted successfully')
        self.assertContains(response, 'I need help without an account.')
        ticket = Ticket.objects.get()
        self.assertIsNone(ticket.customer)
        self.assertEqual(ticket.requester_email, 'guest@example.com')
        self.assertEqual(ticket.priority, self.medium_priority)
        self.assertIsNone(ticket.department)
        self.assertEqual(ticket.messages.count(), 1)

    def test_profile_excludes_email_and_is_editable_by_customer(self):
        self.client.force_login(self.customer)
        page = self.client.get('/supportdesk/profile/')
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, 'name="email"')
        self.assertNotContains(page, 'email_notifications')
        self.assertContains(page, 'href="/supportdesk/profile/"')
        response = self.client.post('/supportdesk/profile/', {'first_name': 'Jane', 'last_name': 'Doe', 'email': 'changed@example.com'})
        self.assertEqual(response.status_code, 302)
        self.customer.refresh_from_db()
        self.assertEqual((self.customer.first_name, self.customer.last_name), ('Jane', 'Doe'))
        self.assertEqual(self.customer.email, 'customer@example.com')
        self.client.force_login(self.agent)
        agent_profile = self.client.get('/supportdesk/profile/')
        self.assertContains(agent_profile, 'Account settings')
        self.assertContains(agent_profile, 'name="username"')
        self.assertContains(agent_profile, 'name="email"')
        self.assertContains(agent_profile, 'name="old_password"')
        self.assertEqual(self.client.post('/supportdesk/profile/', {'username': 'agent-updated', 'email': 'updated@example.com'}).status_code, 302)
        self.agent.refresh_from_db()
        self.assertEqual((self.agent.username, self.agent.email), ('agent-updated', 'updated@example.com'))

    def test_agent_nav_hides_reports_and_conversation_refresh_endpoint(self):
        ticket = Ticket.objects.create(subject='Live chat', description='Hello', customer=self.customer, category=self.category, priority=self.priority, status=self.statuses['new'])
        TicketMessage.objects.create(ticket=ticket, author=self.customer, body='First message')
        TicketMessage.objects.create(ticket=ticket, author=self.agent, body='Agent reply')
        TicketMessage.objects.create(ticket=ticket, author=self.agent, body='Secret staff note', is_internal=True)
        other = get_user_model().objects.create_user('other-user@example.com', password='ChangeMe123!')
        self.client.force_login(other)
        self.assertEqual(self.client.get(f'/supportdesk/tickets/{ticket.pk}/messages/').status_code, 404)
        self.client.force_login(self.customer)
        customer_detail = self.client.get(f'/supportdesk/tickets/{ticket.pk}/')
        self.assertContains(customer_detail, 'Refresh conversation')
        self.assertContains(customer_detail, f'data-conversation-url="/supportdesk/tickets/{ticket.pk}/messages/"')
        customer_refresh = self.client.get(f'/supportdesk/tickets/{ticket.pk}/messages/')
        self.assertEqual(customer_refresh.status_code, 200)
        customer_payload = customer_refresh.json()
        self.assertIn('First message', customer_payload['html'])
        self.assertIn('Agent reply', customer_payload['html'])
        self.assertNotIn('Secret staff note', customer_payload['html'])
        self.assertEqual(customer_payload['message_count'], 2)
        self.assertIn('class="message outgoing"', customer_payload['html'].split('First message')[0].split('<article')[-1])
        self.assertIn('class="message agent"', customer_payload['html'].split('Agent reply')[0].split('<article')[-1])
        self.assertIn(f'Agent ({self.agent.username})', customer_payload['html'])
        self.assertEqual(self.client.post(f'/supportdesk/tickets/{ticket.pk}/priority/', {'priority': self.medium_priority.pk}).status_code, 403)
        self.client.force_login(self.agent)
        detail = self.client.get(f'/supportdesk/tickets/{ticket.pk}/')
        self.assertNotContains(detail, 'href="/supportdesk/reports/"')
        self.assertContains(detail, 'Refresh conversation')
        self.assertContains(detail, 'Update priority')
        self.assertContains(detail, 'Add note')
        self.assertNotContains(detail, 'Add internal note')
        self.assertNotContains(detail, 'type="checkbox" name="is_internal"')
        self.assertContains(detail, 'Secret staff note')
        self.assertContains(detail, f'data-conversation-url="/supportdesk/tickets/{ticket.pk}/messages/"')
        refreshed = self.client.get(f'/supportdesk/tickets/{ticket.pk}/messages/')
        self.assertEqual(refreshed.status_code, 200)
        payload = refreshed.json()
        self.assertIn('First message', payload['html'])
        self.assertIn('Agent reply', payload['html'])
        self.assertNotIn('Secret staff note', payload['html'])
        self.assertIn('Secret staff note', payload['notes_html'])
        self.assertEqual(payload['message_count'], 2)
        self.assertEqual(payload['note_count'], 1)
        note = ticket.messages.get(is_internal=True)
        self.assertEqual(self.client.post(f'/supportdesk/tickets/{ticket.pk}/notes/{note.pk}/edit/', {'body': 'Updated note'}).status_code, 302)
        note.refresh_from_db()
        self.assertEqual(note.body, 'Updated note')
        self.client.force_login(self.customer)
        self.assertEqual(self.client.post(f'/supportdesk/tickets/{ticket.pk}/notes/{note.pk}/edit/', {'body': 'Hacked'}).status_code, 403)
        self.assertEqual(self.client.post(f'/supportdesk/tickets/{ticket.pk}/notes/{note.pk}/delete/').status_code, 403)
        self.client.force_login(self.agent)
        self.assertEqual(self.client.post(f'/supportdesk/tickets/{ticket.pk}/notes/{note.pk}/delete/').status_code, 302)
        self.assertFalse(ticket.messages.filter(pk=note.pk).exists())
        self.assertNotIn('outgoing', payload['html'].split('First message')[0].split('<article')[-1])
        self.assertNotIn('agent', payload['html'].split('First message')[0].split('<article')[-1])
        self.assertIn('class="message agent outgoing"', payload['html'].split('Agent reply')[0].split('<article')[-1])
        self.assertEqual(self.client.post(f'/supportdesk/tickets/{ticket.pk}/priority/', {'priority': self.medium_priority.pk}).status_code, 302)
        ticket.refresh_from_db()
        self.assertEqual(ticket.priority, self.medium_priority)
        self.assertEqual(self.client.get(f'/supportdesk/tickets/{ticket.pk}/messages/').json()['priority_slug'], 'medium')
        Ticket.objects.filter(pk=ticket.pk).update(status=self.statuses['done'])
        self.assertEqual(self.client.post(f'/supportdesk/tickets/{ticket.pk}/priority/', {'priority': self.priority.pk}).status_code, 409)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get('/supportdesk/dashboard/'), 'href="/supportdesk/reports/"')
