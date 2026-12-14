(() => {
    'use strict';

    const dialog = document.getElementById('confirmation-dialog');
    if (!dialog) return;

    const title = document.getElementById('confirmation-title');
    const message = document.getElementById('confirmation-message');
    const approve = document.getElementById('confirmation-approve');
    const cancelButton = dialog.querySelector('.confirmation-cancel');

    let pending = null;
    let approvedForm = null;
    let backdropPressed = false;
    const submitting = new Map();

    function details(form, submitter) {
        const label = form.dataset.confirmLabel
            || (submitter && (submitter.textContent.trim() || submitter.value))
            || 'Confirm';
        const verb = label.toLowerCase();
        const tone = form.dataset.confirmTone
            || (/\b(delete|remove|hide)\b/.test(verb) ? 'danger'
                : /\b(restore|publish)\b/.test(verb) ? 'positive' : 'neutral');
        return {
            label,
            title: form.dataset.confirmTitle || label + '?',
            message: form.dataset.confirm || 'Are you sure you want to continue?',
            tone: ['danger', 'positive', 'neutral'].includes(tone) ? tone : 'neutral'
        };
    }

    function releaseForm(form) {
        const state = submitting.get(form);
        if (!state) return;
        if (state.button && state.changed) {
            state.button.disabled = state.disabled;
            if (state.button.tagName === 'INPUT') state.button.value = state.label;
            else state.button.textContent = state.label;
        }
        submitting.delete(form);
    }

    function lockForm(form, event) {
        const button = event.submitter || form.querySelector('button[type="submit"], input[type="submit"]');
        const state = {button, disabled: button?.disabled, label: button?.tagName === 'INPUT' ? button.value : button?.textContent, changed: false};
        submitting.set(form, state);
        // Let the browser serialize the original submitter's name/value first.
        // A later handler that prevents submission must not leave the form locked.
        window.setTimeout(() => {
            if (submitting.get(form) !== state) return;
            if (event.defaultPrevented) {
                releaseForm(form);
                return;
            }
            if (button && button.isConnected) {
                state.changed = true;
                button.disabled = true;
                if (button.tagName === 'INPUT') button.value = 'Processing…';
                else button.textContent = 'Processing…';
            }
        }, 0);
    }

    function openDialog(form, submitter) {
        const config = details(form, submitter);
        pending = {form, submitter, opener: document.activeElement};
        title.textContent = config.title;
        message.textContent = config.message;
        approve.textContent = config.label;
        dialog.dataset.tone = config.tone;
        dialog.showModal();
        document.body.classList.add('confirmation-open');
        // Focus Cancel, not the destructive action.
        cancelButton.focus();
    }

    function closeDialog(restoreFocus) {
        const previous = pending;
        pending = null;
        if (dialog.open) dialog.close();
        document.body.classList.remove('confirmation-open');
        if (restoreFocus && previous?.opener?.isConnected) previous.opener.focus();
        return previous;
    }

    // Delegate once at the shared layout level; includes forms inserted later.
    // Only explicitly annotated forms require confirmation.
    document.addEventListener('submit', event => {
        const form = event.target;
        if (!(form instanceof HTMLFormElement) || !form.hasAttribute('data-confirm')) return;
        if (approvedForm === form && !submitting.has(form)) {
            approvedForm = null;
            lockForm(form, event);
            return;
        }
        event.preventDefault();
        event.stopImmediatePropagation();
        if (submitting.has(form) || pending) return;
        if (typeof dialog.showModal !== 'function') return; // Fail closed on unsupported browsers.
        openDialog(form, event.submitter || null);
    }, true);

    approve.addEventListener('click', () => {
        if (!pending) return;
        const {form, submitter} = closeDialog(false);
        if (!form.isConnected || submitting.has(form)) return;
        approvedForm = form;
        try {
            // Preserve normal validation, POST/CSRF fields and submitter semantics.
            // The capture listener approves this one submission only.
            if (submitter && submitter.form === form) form.requestSubmit(submitter);
            else form.requestSubmit();
        } finally {
            if (approvedForm === form) approvedForm = null;
        }
    });

    dialog.querySelectorAll('[data-confirm-cancel]').forEach(button => {
        button.addEventListener('click', () => closeDialog(true));
    });
    dialog.addEventListener('cancel', event => {
        event.preventDefault();
        closeDialog(true);
    });
    // A backdrop click cancels. A pointer gesture beginning inside does not.
    function outside(event) {
        const rect = dialog.getBoundingClientRect();
        return event.target === dialog && (event.clientX < rect.left || event.clientX > rect.right
            || event.clientY < rect.top || event.clientY > rect.bottom);
    }
    dialog.addEventListener('pointerdown', event => { backdropPressed = outside(event); });
    dialog.addEventListener('click', event => {
        if (backdropPressed && outside(event)) closeDialog(true);
        backdropPressed = false;
    });
    dialog.addEventListener('close', () => {
        if (!dialog.open && pending) closeDialog(true);
        if (!dialog.open) document.body.classList.remove('confirmation-open');
    });

    // Restore controls when the browser restores this page from its back/forward cache.
    window.addEventListener('pageshow', event => {
        if (event.persisted) {
            closeDialog(false);
            [...submitting.keys()].forEach(releaseForm);
            approvedForm = null;
        }
    });
})();
