/**
 * kwip.tech — Application JavaScript
 *
 * Vanilla JS for: modals, toasts, file upload, confirmations, tabs.
 * No dependencies required.
 */

(function () {
  'use strict';

  // ========================================================================
  // Toast Auto-Dismiss
  // ========================================================================

  function initToasts() {
    var container = document.getElementById('toast-container');
    if (!container) return;

    var toasts = container.querySelectorAll('.toast');

    toasts.forEach(function (toast) {
      // Auto-dismiss after 5 seconds
      var timer = setTimeout(function () {
        dismissToast(toast);
      }, 5000);

      // Manual close
      var closeBtn = toast.querySelector('.toast-close');
      if (closeBtn) {
        closeBtn.addEventListener('click', function () {
          clearTimeout(timer);
          dismissToast(toast);
        });
      }
    });
  }

  function dismissToast(toast) {
    toast.classList.add('toast-dismissing');
    toast.addEventListener('animationend', function () {
      toast.remove();
      // Remove container if empty
      var container = document.getElementById('toast-container');
      if (container && container.children.length === 0) {
        container.remove();
      }
    }, { once: true });
  }

  // ========================================================================
  // Modal Open / Close
  // ========================================================================

  function initModals() {
    // Open buttons: data-modal-open="modal-id"
    document.addEventListener('click', function (e) {
      var openBtn = e.target.closest('[data-modal-open]');
      if (openBtn) {
        e.preventDefault();
        var modalId = openBtn.getAttribute('data-modal-open');
        openModal(modalId);
      }

      // Close buttons: data-modal-close="modal-id"
      var closeBtn = e.target.closest('[data-modal-close]');
      if (closeBtn) {
        e.preventDefault();
        var modalId = closeBtn.getAttribute('data-modal-close');
        closeModal(modalId);
      }
    });

    // Escape key closes all open modals
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        var openModals = document.querySelectorAll('.modal-overlay:not(.hidden)');
        openModals.forEach(function (modal) {
          var id = modal.id.replace('modal-', '');
          closeModal(id);
        });
      }
    });
  }

  function openModal(id) {
    var modal = document.getElementById('modal-' + id);
    if (!modal) return;

    modal.classList.remove('hidden');
    document.body.style.overflow = 'hidden';

    // Focus first focusable element
    requestAnimationFrame(function () {
      var focusable = modal.querySelector(
        'button:not([data-modal-close]), input, textarea, select, [tabindex]:not([tabindex="-1"])'
      );
      if (focusable) focusable.focus();
    });
  }

  function closeModal(id) {
    var modal = document.getElementById('modal-' + id);
    if (!modal) return;

    modal.classList.add('hidden');

    // Restore scrolling if no other modals are open
    var openModals = document.querySelectorAll('.modal-overlay:not(.hidden)');
    if (openModals.length === 0) {
      document.body.style.overflow = '';
    }
  }

  // Expose globally for programmatic use
  window.openModal = openModal;
  window.closeModal = closeModal;

  // ========================================================================
  // File Upload Drag-and-Drop
  // ========================================================================

  function initDropZones() {
    var dropZones = document.querySelectorAll('.drop-zone');

    dropZones.forEach(function (zone) {
      var input = zone.querySelector('input[type="file"]');

      // Prevent default drag behaviors on zone
      ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(function (eventName) {
        zone.addEventListener(eventName, function (e) {
          e.preventDefault();
          e.stopPropagation();
        });
      });

      // Highlight on drag enter/over
      ['dragenter', 'dragover'].forEach(function (eventName) {
        zone.addEventListener(eventName, function () {
          zone.classList.add('drop-zone-active');
        });
      });

      // Remove highlight on drag leave/drop
      ['dragleave', 'drop'].forEach(function (eventName) {
        zone.addEventListener(eventName, function () {
          zone.classList.remove('drop-zone-active');
        });
      });

      // Handle dropped files
      zone.addEventListener('drop', function (e) {
        if (!input) return;

        var files = e.dataTransfer.files;
        if (files.length > 0) {
          input.files = files;

          // Trigger change event for any listeners
          var event = new Event('change', { bubbles: true });
          input.dispatchEvent(event);
        }
      });

      // Update zone text when files selected
      if (input) {
        input.addEventListener('change', function () {
          var label = zone.querySelector('.drop-zone-label');
          if (!label) return;

          if (input.files.length === 1) {
            label.textContent = input.files[0].name;
          } else if (input.files.length > 1) {
            label.textContent = input.files.length + ' files selected';
          }
        });
      }
    });
  }

  // ========================================================================
  // Confirmation Dialogs
  // ========================================================================

  function initConfirmations() {
    // Usage: <button data-confirm="Are you sure?" data-confirm-action="/delete/123/">Delete</button>
    // Or:    <a href="/delete/" data-confirm="Are you sure?">Delete</a>
    document.addEventListener('click', function (e) {
      var trigger = e.target.closest('[data-confirm]');
      if (!trigger) return;

      e.preventDefault();

      var message = trigger.getAttribute('data-confirm');
      var actionUrl = trigger.getAttribute('data-confirm-action') || trigger.getAttribute('href');
      var method = trigger.getAttribute('data-confirm-method') || 'POST';

      showConfirmDialog(message, function () {
        if (method.toUpperCase() === 'GET' || trigger.tagName === 'A') {
          window.location.href = actionUrl;
        } else {
          // Submit via form for POST/DELETE
          var form = document.createElement('form');
          form.method = method;
          form.action = actionUrl;
          form.style.display = 'none';

          // Include CSRF token
          var csrfToken = getCSRFToken();
          if (csrfToken) {
            var csrfInput = document.createElement('input');
            csrfInput.type = 'hidden';
            csrfInput.name = 'csrfmiddlewaretoken';
            csrfInput.value = csrfToken;
            form.appendChild(csrfInput);
          }

          document.body.appendChild(form);
          form.submit();
        }
      });
    });
  }

  function showConfirmDialog(message, onConfirm) {
    // Create overlay
    var overlay = document.createElement('div');
    overlay.className = 'confirm-overlay';
    overlay.innerHTML =
      '<div class="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl mx-4">' +
        '<div class="flex items-start gap-4">' +
          '<div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-red-100">' +
            '<svg class="h-5 w-5 text-red-600" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20" fill="currentColor">' +
              '<path fill-rule="evenodd" d="M8.485 2.495c.673-1.167 2.357-1.167 3.03 0l6.28 10.875c.673 1.167-.17 2.625-1.516 2.625H3.72c-1.347 0-2.189-1.458-1.515-2.625L8.485 2.495ZM10 6a.75.75 0 0 1 .75.75v3.5a.75.75 0 0 1-1.5 0v-3.5A.75.75 0 0 1 10 6Zm0 9a1 1 0 1 0 0-2 1 1 0 0 0 0 2Z" clip-rule="evenodd" />' +
            '</svg>' +
          '</div>' +
          '<div>' +
            '<h3 class="text-base font-semibold text-slate-900">Confirm Action</h3>' +
            '<p class="mt-1 text-sm text-slate-600">' + escapeHtml(message) + '</p>' +
          '</div>' +
        '</div>' +
        '<div class="mt-6 flex justify-end gap-3">' +
          '<button type="button" class="confirm-cancel rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:ring-offset-2">Cancel</button>' +
          '<button type="button" class="confirm-ok rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-2">Confirm</button>' +
        '</div>' +
      '</div>';

    document.body.appendChild(overlay);
    document.body.style.overflow = 'hidden';

    var cancelBtn = overlay.querySelector('.confirm-cancel');
    var okBtn = overlay.querySelector('.confirm-ok');

    function cleanup() {
      overlay.remove();
      var openModals = document.querySelectorAll('.modal-overlay:not(.hidden), .confirm-overlay');
      if (openModals.length === 0) {
        document.body.style.overflow = '';
      }
    }

    cancelBtn.addEventListener('click', cleanup);
    okBtn.addEventListener('click', function () {
      cleanup();
      if (onConfirm) onConfirm();
    });

    // Close on Escape
    function onEscape(e) {
      if (e.key === 'Escape') {
        cleanup();
        document.removeEventListener('keydown', onEscape);
      }
    }
    document.addEventListener('keydown', onEscape);

    // Focus confirm button
    okBtn.focus();
  }

  function escapeHtml(str) {
    var div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  function getCSRFToken() {
    // From cookie
    var cookies = document.cookie.split(';');
    for (var i = 0; i < cookies.length; i++) {
      var cookie = cookies[i].trim();
      if (cookie.startsWith('csrftoken=')) {
        return cookie.substring('csrftoken='.length);
      }
    }
    // From hidden input
    var input = document.querySelector('input[name="csrfmiddlewaretoken"]');
    return input ? input.value : null;
  }

  // ========================================================================
  // Tab Switching
  // ========================================================================

  function initTabs() {
    // Usage:
    //   <div data-tabs>
    //     <div class="flex gap-4 border-b border-slate-200">
    //       <button class="tab-button tab-active" data-tab="overview">Overview</button>
    //       <button class="tab-button" data-tab="files">Files</button>
    //     </div>
    //     <div class="tab-panel tab-panel-active" data-tab-panel="overview">...</div>
    //     <div class="tab-panel" data-tab-panel="files">...</div>
    //   </div>

    document.addEventListener('click', function (e) {
      var tabBtn = e.target.closest('[data-tab]');
      if (!tabBtn) return;

      var tabGroup = tabBtn.closest('[data-tabs]');
      if (!tabGroup) return;

      var tabName = tabBtn.getAttribute('data-tab');

      // Deactivate all tabs in group
      tabGroup.querySelectorAll('[data-tab]').forEach(function (btn) {
        btn.classList.remove('tab-active');
      });

      // Activate clicked tab
      tabBtn.classList.add('tab-active');

      // Hide all panels, show target
      tabGroup.querySelectorAll('[data-tab-panel]').forEach(function (panel) {
        panel.classList.remove('tab-panel-active');
      });

      var targetPanel = tabGroup.querySelector('[data-tab-panel="' + tabName + '"]');
      if (targetPanel) {
        targetPanel.classList.add('tab-panel-active');
      }
    });
  }

  // ========================================================================
  // Initialize Everything on DOM Ready
  // ========================================================================

  function init() {
    initToasts();
    initModals();
    initDropZones();
    initConfirmations();
    initTabs();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
