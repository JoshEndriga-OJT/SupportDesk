from django.urls import include, path

urlpatterns = [path('supportdesk/', include('supportdesk.urls'))]
urlpatterns.insert(0, path('', include(('supportdesk.urls', 'supportdesk_root'), namespace='supportdesk_root')))
