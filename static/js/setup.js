/* AniBase v2 — Setup Onboarding Controller */
document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('setupForm') || document.querySelector('.setup-card');
    const message = document.getElementById('settingsPickerMessage');
    const list = document.getElementById('setupLibraryPathList');
    const addButton = document.getElementById('setupAddLibraryPath');
    const themeInputs = document.querySelectorAll('input[name="theme_preset"]');
    const pickFolderUrl = form?.dataset.pickFolderUrl || '/settings/pick-folder';
    let pathIndex = list ? list.querySelectorAll('.settings-path-row').length : 0;

    function showPickerMessage(text, isError) {
        if (!message) return;
        const msgText = message.querySelector('.setup-picker-msg-text') || message;
        msgText.textContent = text;
        message.classList.toggle('error', Boolean(isError));
        message.classList.toggle('active', Boolean(text));
        message.hidden = !text;
    }

    function updateRemoveButtons() {
        if (!list) return;
        const rows = list.querySelectorAll('.settings-path-row');
        rows.forEach((row, idx) => {
            const removeButton = row.querySelector('.settings-remove-path-btn');
            if (removeButton) removeButton.disabled = rows.length <= 1;
            const input = row.querySelector('input');
            if (input) {
                input.setAttribute('aria-label', `Anime library folder ${idx + 1}`);
                input.setAttribute('aria-describedby', 'setupFolderHelp');
            }
        });
        const label = document.querySelector('.setup-field-label');
        const firstInput = rows[0]?.querySelector('input');
        if (label && firstInput) {
            label.htmlFor = firstInput.id;
        }
    }

    function addPathRow(value = '') {
        if (!list || !list.firstElementChild) return null;
        const index = pathIndex;
        pathIndex += 1;
        const row = list.firstElementChild.cloneNode(true);
        const input = row.querySelector('input');
        if (input) {
            input.id = `setup_library_path_${index}`;
            input.value = value;
        }
        const browse = row.querySelector('[data-target]');
        if (browse && input) {
            browse.dataset.target = input.id;
            browse.disabled = false;
        }
        list.appendChild(row);
        updateRemoveButtons();
        return row;
    }

    async function openPathPicker(button, target) {
        const labelSpan = button.querySelector('span');
        const originalText = labelSpan ? labelSpan.textContent : button.textContent;

        showPickerMessage('', false);
        button.disabled = true;
        if (labelSpan) labelSpan.textContent = 'Opening...';
        else button.textContent = 'Opening...';

        const actionToken =
            window.ANIBASE_ACTION_TOKEN
            || document.querySelector('input[name="action_token"]')?.value
            || '';

        try {
            const response = await fetch(pickFolderUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': actionToken,
                    'X-Action-Token': actionToken,
                },
                body: JSON.stringify({ action_token: actionToken }),
            });
            const data = await response.json();
            if (!response.ok || data.error) {
                showPickerMessage(
                    data.message || data.error || 'Folder picker unavailable. Enter the folder path manually.',
                    true,
                );
                return '';
            }
            if (data.path && target) target.value = data.path;
            return data.path || '';
        } catch (_) {
            showPickerMessage('Folder picker unavailable. Enter the folder path manually.', true);
            return '';
        } finally {
            button.disabled = false;
            if (labelSpan) labelSpan.textContent = originalText;
            else button.textContent = originalText;
        }
    }

    if (addButton) {
        addButton.addEventListener('click', () => {
            if (!list) return;
            const emptyInput = Array.from(list.querySelectorAll('input[name="library_paths"]'))
                .find((input) => !input.value.trim());
            const input = emptyInput || addPathRow()?.querySelector('input');
            if (input) input.focus();
        });
    }

    if (list) {
        list.addEventListener('click', (event) => {
            const removeButton = event.target.closest('.settings-remove-path-btn');
            if (!removeButton) return;
            const rows = list.querySelectorAll('.settings-path-row');
            if (rows.length <= 1) {
                const input = rows[0]?.querySelector('input');
                if (input) input.value = '';
                return;
            }
            removeButton.closest('.settings-path-row')?.remove();
            updateRemoveButtons();
        });
        updateRemoveButtons();
    }

    document.addEventListener('click', async (event) => {
        const button = event.target.closest('.settings-browse-btn[data-picker][data-target]');
        if (!button) return;
        const target = document.getElementById(button.dataset.target);
        await openPathPicker(button, target);
    });

    themeInputs.forEach((input) => {
        input.addEventListener('change', () => {
            if (input.checked) {
                document.documentElement.dataset.theme = input.value || 'dark-blue';
            }
        });
    });
    const selectedTheme = document.querySelector('input[name="theme_preset"]:checked');
    if (selectedTheme) {
        document.documentElement.dataset.theme = selectedTheme.value;
    }

    if (form && list) {
        form.addEventListener('submit', (event) => {
            const inputs = Array.from(list.querySelectorAll('input[name="library_paths"]'));
            if (!inputs.some((input) => input.value.trim())) {
                event.preventDefault();
                showPickerMessage('Add at least one anime library folder to continue.', true);
                if (inputs[0]) inputs[0].focus();
                return;
            }
            const submit = form.querySelector('[type="submit"]');
            const submitLabel = submit ? submit.querySelector('.setup-start-label') : null;
            if (submit) {
                submit.disabled = true;
                submit.setAttribute('aria-busy', 'true');
            }
            if (submitLabel) submitLabel.textContent = 'Saving settings...';
        });
    }

    window.addEventListener('pageshow', () => {
        const submit = document.querySelector('.setup-start-btn');
        const submitLabel = submit ? submit.querySelector('.setup-start-label') : null;
        if (submit) {
            submit.disabled = false;
            submit.removeAttribute('aria-busy');
        }
        if (submitLabel) {
            submitLabel.textContent = submit.dataset.defaultLabel || 'Save & Scan Library';
        }
    });
});
