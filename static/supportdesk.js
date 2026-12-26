document.addEventListener('DOMContentLoaded', function () {
  document.querySelectorAll('input[type="password"]').forEach(function (input) {
    if (input.dataset.revealAdded) return;
    input.dataset.revealAdded = '1';
    var wrapper = document.createElement('div');
    wrapper.className = 'password-wrap';
    input.parentNode.insertBefore(wrapper, input);
    wrapper.appendChild(input);
    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'password-toggle';
    button.textContent = 'Show';
    button.setAttribute('aria-label', 'Show password');
    button.addEventListener('click', function () {
      var visible = input.type === 'text';
      input.type = visible ? 'password' : 'text';
      button.textContent = visible ? 'Show' : 'Hide';
      button.setAttribute('aria-label', visible ? 'Show password' : 'Hide password');
    });
    wrapper.appendChild(button);
  });

  document.querySelectorAll('[data-ticket-review]').forEach(function (form) {
    var modal = document.querySelector('[data-review-modal]');
    if (!modal) return;
    var confirmed = false;
    form.addEventListener('submit', function (event) {
      if (confirmed) return;
      event.preventDefault();
      ['requester_name', 'requester_email', 'requester_phone', 'subject', 'description', 'category'].forEach(function (name) {
        var input = form.elements[name];
        var output = modal.querySelector('[data-review-field="' + name + '"]');
        if (!input || !output) return;
        if (input.tagName === 'SELECT') {
          output.textContent = input.options[input.selectedIndex].text;
        } else {
          output.textContent = input.value.trim() || 'Not provided';
        }
      });
      modal.hidden = false;
      modal.classList.add('is-open');
      modal.querySelector('[data-review-confirm]').focus();
    });
    modal.querySelectorAll('[data-review-close]').forEach(function (button) {
      button.addEventListener('click', function () {
        modal.hidden = true;
        modal.classList.remove('is-open');
      });
    });
    modal.querySelector('[data-review-confirm]').addEventListener('click', function () {
      confirmed = true;
      form.submit();
    });
  });

  document.querySelectorAll('.reply textarea, .internal-note-form textarea').forEach(function (textarea) {
    textarea.addEventListener('keydown', function (event) {
      if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        var form = textarea.closest('form');
        if (!form || !textarea.value.trim()) return;
        if (form.requestSubmit) {
          form.requestSubmit();
        } else {
          form.submit();
        }
      }
    });
  });

  var conversation = document.querySelector('[data-conversation-url]');
  if (conversation) {
    var refreshUrl = conversation.dataset.conversationUrl;
    var refreshBtn = document.querySelector('[data-refresh-conversation]');
    var statusLabel = document.querySelector('[data-conversation-status]');
    var statusPill = document.querySelector('.ticket-badges .pill');
    var priorityPill = document.querySelector('.ticket-badges .priority');
    var inFlight = false;
    var isClosed = false;

    var refreshConversation = function (manual) {
      if (inFlight) return;
      inFlight = true;
      if (manual && refreshBtn) {
        refreshBtn.disabled = true;
        refreshBtn.textContent = 'Refreshing…';
      }
      fetch(refreshUrl, { headers: { 'Accept': 'application/json' }, credentials: 'same-origin' })
        .then(function (response) {
          if (!response.ok) throw new Error('Refresh failed');
          return response.json();
        })
        .then(function (data) {
          if (conversation.innerHTML !== data.html) {
            conversation.innerHTML = data.html;
          }
          var notesList = document.querySelector('[data-notes-list]');
          if (notesList && typeof data.notes_html === 'string' && !notesList.querySelector('details.note-edit[open]') && notesList.innerHTML !== data.notes_html) {
            notesList.innerHTML = data.notes_html;
          }
          conversation.dataset.conversationCount = String(data.message_count);
          if (statusPill && data.status_name && statusPill.textContent !== data.status_name) {
            statusPill.textContent = data.status_name;
          }
          if (priorityPill && data.priority_name) {
            priorityPill.textContent = data.priority_name;
            if (data.priority_slug) {
              priorityPill.className = 'priority ' + data.priority_slug;
            }
          }
          if (data.is_closed && !isClosed) {
            isClosed = true;
            if (statusLabel) statusLabel.textContent = 'Ticket is Done';
            var replyForm = document.querySelector('form.reply');
            if (replyForm) {
              var notice = document.createElement('p');
              notice.className = 'panel form-panel';
              notice.textContent = 'This ticket is Done. The conversation is read-only.';
              replyForm.replaceWith(notice);
            }
          } else if (statusLabel && !isClosed) {
            statusLabel.textContent = 'Auto-refreshes every 5s · Updated ' + new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
          }
        })
        .catch(function () {
          if (statusLabel) statusLabel.textContent = 'Auto-refresh paused (connection issue)';
        })
        .finally(function () {
          inFlight = false;
          if (refreshBtn) {
            refreshBtn.disabled = false;
            refreshBtn.textContent = 'Refresh conversation';
          }
        });
    };

    if (refreshBtn) {
      refreshBtn.addEventListener('click', function () {
        refreshConversation(true);
      });
    }

    var timer = window.setInterval(function () {
      if (document.hidden || isClosed) return;
      refreshConversation(false);
    }, 5000);

    document.addEventListener('visibilitychange', function () {
      if (!document.hidden && !isClosed) refreshConversation(false);
    });
  }
});
