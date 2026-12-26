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
});
