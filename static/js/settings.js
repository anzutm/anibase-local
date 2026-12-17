/* ==========================================================================
   AniBase v2 — Settings Page Controller
   Extracted from inline scripts; zero template tags, 100% English UI,
   inline SVG icons, and CSS-class-driven state feedback.
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
    const SVG_ICONS = {
        bolt: '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>',
        check: '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"></polyline></svg>',
        crossCircle: '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"></circle><line x1="15" y1="9" x2="9" y2="15"></line><line x1="9" y1="9" x2="15" y2="15"></line></svg>',
        infoCircle: '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>',
        warn: '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>',
        upload: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="17 8 12 3 7 8"></polyline><line x1="12" y1="3" x2="12" y2="15"></line></svg>',
        clock: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>',
        listStatus: '<svg class="mal-status-icon" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="4" cy="6" r="1"></circle><line x1="9" y1="6" x2="21" y2="6"></line><circle cx="4" cy="12" r="1"></circle><line x1="9" y1="12" x2="21" y2="12"></line><circle cx="4" cy="18" r="1"></circle><line x1="9" y1="18" x2="21" y2="18"></line></svg>',
    };

    function getSettingsActionToken() {
        return window.ANIBASE_ACTION_TOKEN || document.querySelector('input[name="action_token"]')?.value || '';
    }

    function escapeHtml(str) {
        if (str === null || str === undefined) return '';
        return String(str).replace(/[&<>"']/g, (c) => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#39;',
        })[c]);
    }

    const savedPill = document.getElementById('settingsSavedPill');
    if (savedPill) {
        setTimeout(() => {
            savedPill.classList.add('is-fading');
            setTimeout(() => { savedPill.hidden = true; }, 350);
        }, 3000);
    }

    document.querySelectorAll('.settings-banner-close').forEach((btn) => {
        btn.addEventListener('click', () => {
            const banner = btn.closest('.settings-banner');
            if (banner) {
                banner.remove();
            }
        });
    });

    document.querySelectorAll('input.settings-path-input').forEach((input) => {
        input.title = input.value;
    });
    document.addEventListener('input', (event) => {
        const input = event.target;
        if (input instanceof HTMLInputElement && input.classList.contains('settings-path-input')) {
            input.title = input.value;
        }
    });

    function initSettingsSelectDropdowns() {
        document.querySelectorAll('.settings-select-control').forEach((control) => {
            const select = control.querySelector('select.settings-input');
            const trigger = control.querySelector('.settings-select-trigger');
            const valueElement = control.querySelector('.settings-select-value');
            const menu = control.querySelector('.settings-select-menu');
            if (!select || !trigger || !valueElement || !menu) return;

            let options = [];
            let optionButtons = [];

            function syncSelection() {
                const selectedOption = options.find((option) => option.value === select.value) || options[0];
                const selectedLabel = selectedOption ? selectedOption.textContent.trim() : '';
                valueElement.textContent = selectedLabel;
                valueElement.title = selectedLabel;
                trigger.disabled = select.disabled;
                optionButtons.forEach((button, index) => {
                    const isSelected = options[index] === selectedOption;
                    button.classList.toggle('is-selected', isSelected);
                    button.setAttribute('aria-selected', String(isSelected));
                });
            }

            function focusOption(index) {
                if (!optionButtons.length) return;
                const boundedIndex = Math.max(0, Math.min(optionButtons.length - 1, index));
                optionButtons[boundedIndex].focus();
            }

            function setOpen(open, focusSelected = false) {
                if (open && !optionButtons.length) return;
                menu.hidden = !open;
                trigger.setAttribute('aria-expanded', String(open));
                if (open && focusSelected) {
                    const selectedIndex = options.findIndex((option) => option.value === select.value);
                    focusOption(selectedIndex < 0 ? 0 : selectedIndex);
                }
            }

            function chooseOption(index) {
                const option = options[index];
                if (!option) return;
                select.value = option.value;
                select.dispatchEvent(new Event('change', { bubbles: true }));
                syncSelection();
                setOpen(false);
                trigger.focus();
            }

            function renderOptions() {
                options = Array.from(select.options).filter((option) => !option.disabled);
                menu.replaceChildren();
                optionButtons = options.map((option, index) => {
                    const button = document.createElement('button');
                    button.type = 'button';
                    button.className = 'settings-select-option';
                    button.id = `${trigger.id || select.id || 'settings_select'}_option_${index}`;
                    button.tabIndex = -1;
                    button.setAttribute('role', 'option');
                    button.title = option.textContent.trim();

                    const label = document.createElement('span');
                    label.textContent = option.textContent.trim();
                    button.appendChild(label);

                    const check = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
                    check.setAttribute('viewBox', '0 0 24 24');
                    check.setAttribute('width', '14');
                    check.setAttribute('height', '14');
                    check.setAttribute('fill', 'none');
                    check.setAttribute('stroke', 'currentColor');
                    check.setAttribute('stroke-width', '2.5');
                    check.setAttribute('stroke-linecap', 'round');
                    check.setAttribute('stroke-linejoin', 'round');
                    check.setAttribute('aria-hidden', 'true');
                    const checkmark = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
                    checkmark.setAttribute('points', '20 6 9 17 4 12');
                    check.appendChild(checkmark);
                    button.appendChild(check);

                    button.addEventListener('click', () => chooseOption(index));
                    button.addEventListener('keydown', (event) => {
                        if (event.key === 'ArrowDown') {
                            event.preventDefault();
                            focusOption(index + 1);
                        } else if (event.key === 'ArrowUp') {
                            event.preventDefault();
                            focusOption(index - 1);
                        } else if (event.key === 'Home') {
                            event.preventDefault();
                            focusOption(0);
                        } else if (event.key === 'End') {
                            event.preventDefault();
                            focusOption(optionButtons.length - 1);
                        } else if (event.key === 'Escape') {
                            event.preventDefault();
                            setOpen(false);
                            trigger.focus();
                        } else if (event.key === 'Enter' || event.key === ' ') {
                            event.preventDefault();
                            chooseOption(index);
                        } else if (event.key === 'Tab') {
                            setOpen(false);
                        }
                    });

                    menu.appendChild(button);
                    return button;
                });
                syncSelection();
            }

            trigger.addEventListener('click', () => setOpen(menu.hidden, menu.hidden));
            trigger.addEventListener('keydown', (event) => {
                if (['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(event.key)) {
                    event.preventDefault();
                    const selectedIndex = options.findIndex((option) => option.value === select.value);
                    setOpen(true);
                    focusOption(event.key === 'ArrowUp' ? options.length - 1 : Math.max(0, selectedIndex));
                } else if (event.key === 'Escape' && !menu.hidden) {
                    event.preventDefault();
                    setOpen(false);
                }
            });

            document.querySelectorAll('label[for]').forEach((label) => {
                if (label.htmlFor !== select.id) return;
                label.addEventListener('click', (event) => {
                    event.preventDefault();
                    trigger.focus();
                    setOpen(true, true);
                });
            });

            document.addEventListener('pointerdown', (event) => {
                if (!control.contains(event.target)) setOpen(false);
            });
            select.addEventListener('change', syncSelection);
            select.form?.addEventListener('reset', () => requestAnimationFrame(syncSelection));
            const optionsObserver = new MutationObserver(renderOptions);
            optionsObserver.observe(select, { childList: true });

            select.tabIndex = -1;
            select.setAttribute('aria-hidden', 'true');
            trigger.hidden = false;
            control.classList.add('is-enhanced');
            renderOptions();
        });
    }

    initSettingsSelectDropdowns();

    function initSettingsNumberSteppers() {
        document.querySelectorAll('.settings-number-control').forEach((control) => {
            const input = control.querySelector('input[type="number"]');
            const upButton = control.querySelector('.settings-number-step--up');
            const downButton = control.querySelector('.settings-number-step--down');
            if (!input || !upButton || !downButton) return;

            function getLimit(value) {
                return value === '' ? null : Number(value);
            }

            function syncButtons() {
                const current = input.valueAsNumber;
                const min = getLimit(input.min);
                const max = getLimit(input.max);
                upButton.disabled = input.disabled || (max !== null && Number.isFinite(current) && current >= max);
                downButton.disabled = input.disabled || (min !== null && Number.isFinite(current) && current <= min);
            }

            function stepInput(direction) {
                if (input.disabled || input.readOnly) return;
                const step = input.step === 'any' ? 1 : (Number(input.step) || 1);
                const min = getLimit(input.min);
                const max = getLimit(input.max);
                let current = input.valueAsNumber;

                if (!Number.isFinite(current)) {
                    current = direction > 0
                        ? (min === null ? 0 : min - step)
                        : (max === null ? 0 : max + step);
                }

                let next = current + direction * step;
                if (min !== null) next = Math.max(min, next);
                if (max !== null) next = Math.min(max, next);
                input.value = String(next);
                input.dispatchEvent(new Event('input', { bubbles: true }));
                input.dispatchEvent(new Event('change', { bubbles: true }));
                syncButtons();
            }

            upButton.addEventListener('click', () => stepInput(1));
            downButton.addEventListener('click', () => stepInput(-1));
            input.addEventListener('input', syncButtons);
            input.addEventListener('change', syncButtons);
            input.form?.addEventListener('reset', () => requestAnimationFrame(syncButtons));
            syncButtons();
        });
    }

    initSettingsNumberSteppers();

    // =========================================================================
    // 1. Preferences Form Dirty State, Floating Dock & Discard
    // =========================================================================
    (function initPreferencesDirtyState() {
        const form = document.getElementById('settingsPreferencesForm');
        if (!form) return;

        const layout = form.querySelector('.settings-layout') || form;
        const backup = document.getElementById('settings-backup');
        if (backup && form.nextElementSibling !== backup && !form.contains(backup)) {
            form.after(backup);
        }

        const status = document.getElementById('settingsSaveStatus');
        const discard = document.getElementById('settingsDiscard');
        const floatingDock = document.getElementById('settingsFloatingDock');
        const initialTheme = document.documentElement.dataset.theme;
        const snapshot = () => JSON.stringify([...new FormData(form)].filter(([name]) => name !== 'action_token'));
        const baseline = snapshot();

        const pathList = form.querySelector('#libraryPathList');
        const originalPaths = pathList ? pathList.innerHTML : '';
        const destination = form.querySelector('#auto_import_destination_root');
        const originalDestinations = destination ? destination.innerHTML : '';
        const originalDestination = destination ? destination.value : '';
        const mappings = form.querySelector('#autoImportMappingList');
        const originalMappings = mappings ? mappings.innerHTML : '';

        let dirty = false;
        function update() {
            dirty = snapshot() !== baseline;
            if (status) {
                const nextText = dirty ? 'You have unsaved changes.' : 'Your preferences are up to date.';
                if (status.textContent !== nextText) {
                    status.textContent = nextText;
                }
            }
            if (discard) discard.hidden = !dirty;
            if (floatingDock) {
                floatingDock.hidden = !dirty;
                floatingDock.classList.toggle('is-visible', dirty);
            }
            form.classList.toggle('has-changes', dirty);
        }

        form.addEventListener('input', update);
        form.addEventListener('change', update);
        const listObserver = new MutationObserver(update);
        if (pathList) listObserver.observe(pathList, { childList: true });
        if (mappings) listObserver.observe(mappings, { childList: true });

        if (discard) {
            discard.addEventListener('click', () => {
                form.reset();
                if (pathList) pathList.innerHTML = originalPaths;
                if (destination) {
                    destination.innerHTML = originalDestinations;
                    destination.value = originalDestination;
                }
                if (mappings) mappings.innerHTML = originalMappings;
                document.documentElement.dataset.theme = initialTheme;
                update();
            });
        }

        document.querySelectorAll('.settings-page form').forEach((item) => {
            item.addEventListener('submit', () => { dirty = false; });
        });
        window.addEventListener('beforeunload', (event) => {
            if (dirty) {
                event.preventDefault();
                event.returnValue = '';
            }
        });
        update();
    })();

    // =========================================================================
    // 2. MyAnimeList Connection Test, Scrobbles Refresh & Queue Resync
    // =========================================================================
    (function initMalModule() {
        const btnTestMal = document.getElementById('btnTestMalConnection');
        const btnRefreshScrobbles = document.getElementById('btnRefreshMalScrobbles');
        const btnResyncQueue = document.getElementById('malResyncQueueBtn');
        const connectMalBtn = document.getElementById('connectMalBtn');
        const malClientIdInput = document.getElementById('mal_client_id');
        const malClientBox = document.querySelector('.mal-custom-client-box');

        function testMalConnection() {
            const feedback = document.getElementById('malTestFeedback');
            const spinIcon = btnTestMal ? btnTestMal.querySelector('.mal-spin-icon') : null;
            const checkIcon = btnTestMal ? btnTestMal.querySelector('.mal-check-icon') : null;
            const btnText = btnTestMal ? btnTestMal.querySelector('.mal-btn-text') : null;
            const tokenBadge = document.getElementById('malTokenBadge');
            const tokenText = document.getElementById('malTokenStatusText');

            if (btnTestMal) btnTestMal.disabled = true;
            if (spinIcon) spinIcon.hidden = false;
            if (checkIcon) checkIcon.hidden = true;
            if (btnText) btnText.textContent = 'Testing...';
            if (feedback) {
                feedback.hidden = true;
                feedback.className = 'settings-test-feedback';
            }

            const token = getSettingsActionToken();
            fetch('/api/mal/test-connection', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-AniBase-Action-Token': token,
                    'X-Action-Token': token,
                },
            })
                .then((r) => r.json())
                .then((data) => {
                    if (data.ok) {
                        if (feedback) {
                            feedback.hidden = false;
                            feedback.className = 'settings-test-feedback success';
                            feedback.innerHTML = `<strong>Connection Verified:</strong> ${escapeHtml(data.message || 'MyAnimeList token is active.')}`;
                        }
                        if (data.token_info && tokenBadge && tokenText) {
                            tokenBadge.className = 'mal-token-pill ' + (data.token_info.badge_class || 'badge-success');
                            tokenBadge.title = 'Token expires at: ' + (data.token_info.expires_at_str || '-');
                            tokenText.textContent = data.token_info.status_label || 'Active';
                        }
                    } else {
                        if (feedback) {
                            feedback.hidden = false;
                            feedback.className = 'settings-test-feedback error';
                            feedback.innerHTML = `<strong>Connection Test Failed:</strong> ${escapeHtml(data.error || 'Failed to verify MyAnimeList token.')}`;
                        }
                        if (tokenBadge && tokenText) {
                            tokenBadge.className = 'mal-token-pill badge-danger';
                            tokenText.textContent = 'Connection Issue';
                        }
                    }
                })
                .catch((err) => {
                    if (feedback) {
                        feedback.hidden = false;
                        feedback.className = 'settings-test-feedback error';
                        feedback.innerHTML = `<strong>Network Error:</strong> ${escapeHtml(err.message || err)}`;
                    }
                })
                .finally(() => {
                    if (btnTestMal) btnTestMal.disabled = false;
                    if (spinIcon) spinIcon.hidden = true;
                    if (checkIcon) checkIcon.hidden = false;
                    if (btnText) btnText.textContent = 'Test Connection';
                });
        }

        function refreshMalRecentScrobbles() {
            const container = document.getElementById('malRecentScrobblesList');
            if (!container) return;

            if (btnRefreshScrobbles) btnRefreshScrobbles.disabled = true;

            fetch('/api/mal/recent-scrobbles?limit=5')
                .then((r) => r.json())
                .then((data) => {
                    if (data.ok && Array.isArray(data.scrobbles)) {
                        if (data.scrobbles.length === 0) {
                            container.innerHTML = `
                                <div class="mal-scrobbles-empty">
                                    ${SVG_ICONS.clock}
                                    <span>No scrobbles recorded yet. Watched episodes will appear here automatically.</span>
                                </div>
                            `;
                        } else {
                            container.innerHTML = data.scrobbles.map((item) => {
                                const safeTitle = escapeHtml(item.title || 'Anime');
                                const statusRaw = String(item.status || 'watching');
                                const statusClass = statusRaw.replace(/[^a-zA-Z0-9_-]/g, '');
                                const statusLabel = escapeHtml(statusRaw.charAt(0).toUpperCase() + statusRaw.slice(1));
                                const epDisplay = escapeHtml((item.ep_num !== null && item.ep_num !== undefined) ? item.ep_num : '?');
                                const timeStr = escapeHtml(item.timestamp_str || '-');
                                return `
                                    <div class="mal-scrobble-item">
                                        <div class="mal-scrobble-info">
                                            <span class="mal-scrobble-title" title="${safeTitle}">${safeTitle}</span>
                                            <span class="mal-scrobble-meta">Episode ${epDisplay} &middot; ${timeStr}</span>
                                        </div>
                                        <span class="mal-status-pill mal-status-${statusClass}">
                                            ${SVG_ICONS.listStatus}
                                            <span>${statusLabel}</span>
                                        </span>
                                    </div>
                                `;
                            }).join('');
                        }
                    }
                })
                .catch((err) => {
                    console.error('Failed to refresh MAL scrobbles:', err);
                })
                .finally(() => {
                    if (btnRefreshScrobbles) btnRefreshScrobbles.disabled = false;
                });
        }

        async function resyncMalQueue() {
            btnResyncQueue.disabled = true;
            btnResyncQueue.textContent = 'Syncing...';
            const token = getSettingsActionToken();
            async function requestSync(query) {
                const response = await fetch('/api/mal/resync-pending?' + query, {
                    method: 'POST',
                    headers: { 'X-AniBase-Action-Token': token },
                });
                const data = await response.json();
                if (!response.ok || !data.ok) throw new Error(data.error || 'Sync failed.');
                return data;
            }

            try {
                let data = await requestSync('background=1');
                const deadline = Date.now() + 60000;
                while (data.pending && Date.now() < deadline) {
                    await new Promise((resolve) => setTimeout(resolve, 1000));
                    data = await requestSync('job=' + encodeURIComponent(data.job));
                }
                if (data.pending) throw new Error('Sync is still running. Refresh recent activity to check its progress.');
                window.location.reload();
            } catch (err) {
                window.AniBaseUI?.toast('Resync error: ' + err.message, { type: 'error' });
            } finally {
                btnResyncQueue.disabled = false;
                btnResyncQueue.textContent = 'Resync Queue';
            }
        }

        if (btnTestMal) btnTestMal.addEventListener('click', testMalConnection);
        if (btnRefreshScrobbles) btnRefreshScrobbles.addEventListener('click', refreshMalRecentScrobbles);
        if (btnResyncQueue) btnResyncQueue.addEventListener('click', resyncMalQueue);

        if (connectMalBtn && malClientIdInput) {
            connectMalBtn.addEventListener('click', (e) => {
                const hasDefaultId = connectMalBtn.dataset.hasDefaultMalId === '1';
                const hasInputId = Boolean(malClientIdInput.value.trim());
                if (!hasDefaultId && !hasInputId) {
                    e.preventDefault();
                    if (malClientBox) malClientBox.open = true;
                    malClientIdInput.focus();
                    malClientIdInput.scrollIntoView({ behavior: 'smooth', block: 'center' });
                    malClientIdInput.classList.add('is-invalid-highlight');
                    setTimeout(() => {
                        malClientIdInput.classList.remove('is-invalid-highlight');
                    }, 2500);
                }
            });
        }
    })();

    // =========================================================================
    // 3. Backup & Restore Interactive Inspection & Selective Restore
    // =========================================================================
    (function initBackupRestoreModule() {
        const exportForm = document.getElementById('backupExportForm');
        const backupInput = document.getElementById('settingsBackupFile');
        const backupName = document.getElementById('settingsBackupFileName');
        const backupSize = document.getElementById('settingsBackupFileSize');
        const inspectCard = document.getElementById('backupInspectCard');
        const defaultSubmitWrap = document.getElementById('backupDefaultSubmitWrap');
        const restoreForm = document.getElementById('backupRestoreForm');
        const restoreFeedback = document.getElementById('backupRestoreFeedback');
        const btnConfirmRestore = document.getElementById('btnConfirmRestore');
        const actionToken = getSettingsActionToken();
        const supportsAjaxRestore = Boolean(window.fetch && window.FormData);

        const statEls = {
            settings: document.getElementById('statSettingsCount'),
            mappings: document.getElementById('statMappingsCount'),
            history: document.getElementById('statHistoryCount'),
            reviews: document.getElementById('statReviewsCount'),
            badge: document.getElementById('backupInspectBadge'),
            date: document.getElementById('backupInspectDate'),
        };

        const checkEls = {
            settings: document.getElementById('chkRestoreSettings'),
            mappings: document.getElementById('chkRestoreMappings'),
            history: document.getElementById('chkRestoreHistory'),
            reviews: document.getElementById('chkRestoreReviews'),
            tracker: document.getElementById('chkRestoreTracker'),
        };

        function formatBytes(bytes) {
            if (!bytes || bytes <= 0) return '0 B';
            const units = ['B', 'KB', 'MB', 'GB'];
            let size = bytes;
            let unitIndex = 0;
            while (size >= 1024 && unitIndex < units.length - 1) {
                size /= 1024;
                unitIndex += 1;
            }
            return (unitIndex === 0 ? size : size.toFixed(1)) + ' ' + units[unitIndex];
        }

        function showRestoreFeedback(message, type) {
            if (!restoreFeedback) return;
            restoreFeedback.className = `backup-inline-feedback backup-inline-feedback--${type}`;
            restoreFeedback.setAttribute('role', type === 'error' ? 'alert' : 'status');
            const messageEl = restoreFeedback.querySelector('.backup-inline-feedback-message');
            if (messageEl) {
                messageEl.textContent = message;
            } else {
                restoreFeedback.textContent = message;
            }
            restoreFeedback.hidden = false;
        }

        if (defaultSubmitWrap && supportsAjaxRestore) {
            defaultSubmitWrap.hidden = true;
        }

        if (exportForm) {
            exportForm.addEventListener('submit', (e) => {
                const checks = exportForm.querySelectorAll('input[type="checkbox"]:checked');
                if (checks.length === 0) {
                    e.preventDefault();
                    window.AniBaseUI?.toast('Please select at least one data section to export.', { type: 'warning' });
                }
            });
        }

        let inspectionRevision = 0;
        if (backupInput && supportsAjaxRestore) {
            backupInput.addEventListener('change', async () => {
                const revision = ++inspectionRevision;
                if (checkEls.tracker) {
                    checkEls.tracker.checked = false;
                    checkEls.tracker.disabled = true;
                }
                if (btnConfirmRestore) btnConfirmRestore.disabled = true;
                const file = backupInput.files && backupInput.files[0];
                if (!file) {
                    if (backupName) backupName.textContent = 'Choose a backup file';
                    if (backupSize) backupSize.textContent = 'JSON files. Preview before restore.';
                    if (inspectCard) inspectCard.hidden = true;
                    if (defaultSubmitWrap) defaultSubmitWrap.hidden = supportsAjaxRestore;
                    if (restoreFeedback) restoreFeedback.hidden = true;
                    return;
                }

                if (backupName) backupName.textContent = file.name;
                if (backupSize) backupSize.textContent = 'Size: ' + formatBytes(file.size);
                if (restoreFeedback) restoreFeedback.hidden = true;

                if (inspectCard) {
                    inspectCard.hidden = false;
                    inspectCard.setAttribute('aria-busy', 'true');
                    if (statEls.badge) statEls.badge.textContent = 'Inspecting file...';
                    if (statEls.date) statEls.date.textContent = 'Reading JSON structure...';
                }
                if (defaultSubmitWrap) defaultSubmitWrap.hidden = true;

                const formData = new FormData();
                formData.append('backup_file', file);
                formData.append('action_token', actionToken);

                try {
                    const response = await fetch('/api/settings/backup/inspect', {
                        method: 'POST',
                        headers: {
                            'X-AniBase-Action-Token': actionToken,
                            'X-Action-Token': actionToken,
                        },
                        body: formData,
                    });

                    const data = await response.json();
                    if (!response.ok || !data.ok) {
                        throw new Error(data.error || 'Invalid backup file');
                    }

                    if (revision !== inspectionRevision) return;
                    const sum = data.summary || {};
                    if (checkEls.tracker) checkEls.tracker.disabled = !sum.has_tracker;
                    if (btnConfirmRestore) btnConfirmRestore.disabled = false;
                    if (statEls.badge) statEls.badge.textContent = `Version ${data.version} Backup`;
                    if (statEls.date) statEls.date.textContent = data.created_at ? `Created: ${data.created_at.slice(0, 10)}` : 'Created: Unknown';
                    if (statEls.settings) statEls.settings.textContent = sum.settings_count || 0;
                    if (statEls.mappings) {
                        const totalMaps = (sum.anilist_mappings_count || 0) + (sum.auto_import_mappings_count || 0) + (sum.episode_display_names_count || 0);
                        statEls.mappings.textContent = totalMaps;
                    }
                    if (statEls.history) {
                        const totalHist = (sum.watch_history_count || 0) + (sum.watch_status_count || 0);
                        statEls.history.textContent = totalHist;
                    }
                    if (statEls.reviews) statEls.reviews.textContent = sum.review_count || 0;

                    if (checkEls.settings) {
                        checkEls.settings.checked = Boolean(sum.has_settings);
                        checkEls.settings.disabled = !sum.has_settings;
                    }
                    if (checkEls.mappings) {
                        checkEls.mappings.checked = Boolean(sum.has_mappings);
                        checkEls.mappings.disabled = !sum.has_mappings;
                    }
                    if (checkEls.history) {
                        checkEls.history.checked = Boolean(sum.has_watch_history);
                        checkEls.history.disabled = !sum.has_watch_history;
                    }
                    if (checkEls.reviews) {
                        checkEls.reviews.checked = Boolean(sum.has_reviews);
                        checkEls.reviews.disabled = !sum.has_reviews;
                    }
                } catch (err) {
                    if (revision !== inspectionRevision) return;
                    if (inspectCard) inspectCard.hidden = true;
                    if (defaultSubmitWrap) defaultSubmitWrap.hidden = false;
                    showRestoreFeedback('Inspection failed: ' + err.message, 'error');
                } finally {
                    if (inspectCard && revision === inspectionRevision) inspectCard.removeAttribute('aria-busy');
                }
            });
        }

        if (restoreForm) {
            restoreForm.addEventListener('submit', async (e) => {
                if (!supportsAjaxRestore) return;

                e.preventDefault();
                const file = backupInput && backupInput.files && backupInput.files[0];
                if (!file) {
                    window.AniBaseUI?.toast('Please select a backup file first.', { type: 'warning' });
                    return;
                }

                if (btnConfirmRestore) {
                    btnConfirmRestore.disabled = true;
                    btnConfirmRestore.setAttribute('aria-busy', 'true');
                    btnConfirmRestore.innerHTML = '<span class="maintenance-spinner"></span> Restoring selected data...';
                }

                if (restoreFeedback) restoreFeedback.hidden = true;

                const formData = new FormData(restoreForm);
                if (e.submitter === btnConfirmRestore && !Object.keys(checkEls).some((key) =>
                    checkEls[key] && checkEls[key].checked && !checkEls[key].disabled)) {
                    showRestoreFeedback('Select at least one section to restore.', 'error');
                    btnConfirmRestore.disabled = false;
                    btnConfirmRestore.removeAttribute('aria-busy');
                    btnConfirmRestore.textContent = 'Restore selected data';
                    return;
                }
                formData.set('action_token', actionToken);

                try {
                    const response = await fetch(restoreForm.action, {
                        method: 'POST',
                        headers: {
                            'X-Requested-With': 'XMLHttpRequest',
                            'Accept': 'application/json',
                            'X-AniBase-Action-Token': actionToken,
                            'X-Action-Token': actionToken,
                        },
                        body: formData,
                    });

                    const data = await response.json();
                    if (!response.ok || !data.ok) {
                        throw new Error(data.error || 'Failed to restore backup');
                    }

                    showRestoreFeedback(data.message || 'Backup restored successfully.', 'success');

                    if (backupInput) backupInput.value = '';
                    if (backupName) backupName.textContent = 'Choose a backup file';
                    if (backupSize) backupSize.textContent = 'JSON files. Preview before restore.';
                    if (inspectCard) inspectCard.hidden = true;
                    if (defaultSubmitWrap) defaultSubmitWrap.hidden = supportsAjaxRestore;
                } catch (err) {
                    console.error('AJAX backup restore error:', err);
                    showRestoreFeedback('Restore failed: ' + err.message, 'error');
                } finally {
                    if (btnConfirmRestore) {
                        btnConfirmRestore.disabled = false;
                        btnConfirmRestore.removeAttribute('aria-busy');
                        btnConfirmRestore.innerHTML = `${SVG_ICONS.upload}<span>Restore selected data</span>`;
                    }
                }
            });
        }
    })();

    // =========================================================================
    // 4. Library Paths, External Player Detection, Picker & Auto-Import
    // =========================================================================
    (function initPathsAndAutoImport() {
        const message = document.getElementById('settingsPickerMessage');
        const libraryPathList = document.getElementById('libraryPathList');
        const addLibraryPath = document.getElementById('addLibraryPath');
        const autoImportDestinationRoot = document.getElementById('auto_import_destination_root');
        const autoImportMappingList = document.getElementById('autoImportMappingList');
        const addAutoImportMapping = document.getElementById('addAutoImportMapping');
        const themeInputs = document.querySelectorAll('input[name="theme_preset"]');
        const autoImportSelects = document.querySelectorAll('.auto-import-target-select');
        const autoImportResolveButtons = document.querySelectorAll('.auto-import-resolve-btn');
        const autoImportClearAllBtn = document.getElementById('autoImportClearAllBtn');
        const validateLibraryPathsBtn = document.getElementById('validateLibraryPathsBtn');
        const moviePathInput = document.getElementById('movie_path');
        const screenshotPrefixInput = document.getElementById('screenshot_filename_prefix');
        const screenshotExampleEl = document.getElementById('screenshotFilenameExample');
        let libraryPathIndex = libraryPathList ? libraryPathList.querySelectorAll('.settings-path-row').length : 0;
        const themeCards = Array.from(document.querySelectorAll('.theme-preset-card[data-theme-choice]'));
        const settingsSectionCount = document.getElementById('settingsSectionCount');
        const settingsLibraryStat = document.getElementById('settingsLibraryStat');
        const settingsMoviesStat = document.getElementById('settingsMoviesStat');
        const settingsStorageStat = document.getElementById('settingsStorageStat');
        const settingsThemeStat = document.getElementById('settingsThemeStat');

        function initializeSettingsSectionEyebrows() {
            const groupBySectionId = new Map();
            document.querySelectorAll('.settings-nav-group').forEach((group) => {
                const label = group.querySelector('.settings-nav-group-label')?.textContent.trim();
                if (!label) return;
                group.querySelectorAll('a[href^="#settings-"]').forEach((link) => {
                    const sectionId = link.getAttribute('href')?.slice(1);
                    if (sectionId) groupBySectionId.set(sectionId, label);
                });
            });

            document.querySelectorAll('.settings-page .settings-card[id^="settings-"]').forEach((section, index) => {
                const eyebrow = section.querySelector('[data-settings-section-eyebrow]');
                const group = groupBySectionId.get(section.id);
                if (eyebrow && group) {
                    eyebrow.textContent = `${String(index + 1).padStart(2, '0')} · ${group}`;
                }
            });
        }

        initializeSettingsSectionEyebrows();

        function initializeThemeSwatches() {
            const root = document.documentElement;
            const originalTheme = root.dataset.theme;
            const tokenPairs = [
                ['--swatch-accent', '--v2-accent'],
                ['--swatch-bright', '--v2-accent-bright'],
                ['--swatch-soft', '--v2-accent-soft'],
                ['--swatch-border', '--v2-accent-border'],
            ];

            try {
                themeCards.forEach((card) => {
                    root.dataset.theme = card.dataset.themeChoice;
                    const themeStyles = getComputedStyle(root);
                    tokenPairs.forEach(([swatchToken, themeToken]) => {
                        const value = themeStyles.getPropertyValue(themeToken).trim();
                        if (value) card.style.setProperty(swatchToken, value);
                    });
                });
            } finally {
                if (originalTheme) {
                    root.dataset.theme = originalTheme;
                } else {
                    root.removeAttribute('data-theme');
                }
            }
        }

        initializeThemeSwatches();

        function updateSettingsHeaderStats() {
            if (settingsSectionCount) {
                settingsSectionCount.textContent = String(document.querySelectorAll('.settings-page .settings-card[id^="settings-"]').length);
            }

            const libraryCounts = Array.from(libraryPathList?.querySelectorAll('.path-feedback-detail') || [])
                .map((item) => item.textContent.match(/(\d[\d,]*)\s+(?:anime\s+)?folders?\b/i))
                .filter(Boolean)
                .map((match) => Number(match[1].replace(/,/g, '')));
            const configuredLibraryPaths = Array.from(libraryPathList?.querySelectorAll('input[name="library_paths"]') || [])
                .filter((input) => input.value.trim()).length;
            if (settingsLibraryStat) {
                const totalFolders = libraryCounts.reduce((sum, count) => sum + count, 0);
                settingsLibraryStat.textContent = libraryCounts.length
                    ? `${totalFolders.toLocaleString('en-US')} folders`
                    : configuredLibraryPaths ? '—' : '0 folders';
            }

            const movieFeedback = document.querySelector('#movie_path_feedback .path-feedback-detail')?.textContent || '';
            const movieCount = movieFeedback.match(/(\d[\d,]*)\s+(?:movie\s+)?files?\b/i);
            if (settingsMoviesStat) {
                settingsMoviesStat.textContent = movieCount
                    ? `${Number(movieCount[1].replace(/,/g, '')).toLocaleString('en-US')} files`
                    : moviePathInput?.value.trim() ? '—' : '0 files';
            }

            const storageText = document.getElementById('libraryDiskText')?.textContent || '';
            const storagePercent = storageText.match(/(\d+(?:\.\d+)?)%\s*(?:disk\s*)?used\b/i);
            if (settingsStorageStat) {
                settingsStorageStat.textContent = storagePercent ? `${storagePercent[1]}%` : '—';
            }

            const selectedTheme = document.querySelector('input[name="theme_preset"]:checked');
            const themeName = selectedTheme?.closest('.theme-preset-card')?.querySelector('.theme-preset-copy strong')?.textContent.trim();
            if (settingsThemeStat) {
                settingsThemeStat.textContent = themeName || '—';
            }
        }

        updateSettingsHeaderStats();
        const statsObserver = new MutationObserver(updateSettingsHeaderStats);
        [libraryPathList, document.getElementById('movie_path_feedback'), document.getElementById('libraryDiskText')]
            .filter(Boolean)
            .forEach((element) => statsObserver.observe(element, { childList: true, subtree: true, characterData: true }));
        document.getElementById('settingsPreferencesForm')?.addEventListener('input', (event) => {
            if (event.target.name === 'library_paths' || event.target.name === 'movie_path') {
                updateSettingsHeaderStats();
            }
        });

        function updateScreenshotFilenamePreview() {
            if (!screenshotPrefixInput || !screenshotExampleEl) return;
            const raw = screenshotPrefixInput.value.trim().replace(/[\\/:*?"<>|]/g, '_');
            const prefix = raw || 'vlcsnap';
            screenshotExampleEl.textContent = `${prefix}-2026-12-11-16h51m00s123.png`;
        }
        if (screenshotPrefixInput && screenshotExampleEl) {
            screenshotPrefixInput.addEventListener('input', updateScreenshotFilenamePreview);
            updateScreenshotFilenamePreview();
        }

        function showPickerMessage(text, isError) {
            if (!message) {
                if (isError) window.AniBaseUI?.toast(text, { type: 'error' });
                return;
            }
            message.textContent = text;
            message.classList.toggle('error', Boolean(isError));
            message.classList.toggle('active', Boolean(text));
        }

        function createLibraryPathRow(value = '') {
            if (!libraryPathList) return;

            const index = libraryPathIndex;
            libraryPathIndex += 1;
            const item = document.createElement('div');
            item.className = 'settings-path-item';
            item.setAttribute('data-path-item', '');
            item.innerHTML = `
                <div class="settings-path-row">
                    <svg class="settings-path-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 7.5A1.5 1.5 0 0 1 4.5 6H10l2 2h7.5A1.5 1.5 0 0 1 21 9.5v8a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 17.5z"></path><path d="M3 9h18"></path></svg>
                    <input
                        class="settings-input settings-path-input"
                        id="library_path_${index}"
                        type="text"
                        name="library_paths"
                        value=""
                        title=""
                        autocomplete="off"
                        placeholder="D:/Anime/Library"
                    >
                    <div class="settings-path-feedback" id="library_path_${index}_feedback" aria-live="polite"></div>
                    <div class="settings-path-actions">
                        <button
                            class="settings-browse-btn"
                            type="button"
                            data-picker="folder"
                            data-target="library_path_${index}"
                        >
                            Browse
                        </button>
                        <button
                            class="settings-remove-path-btn"
                            type="button"
                            aria-label="Remove library path"
                        >
                            <svg class="settings-remove-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"></path><path d="M8 6V4h8v2"></path><path d="m19 6-1 14H6L5 6"></path><path d="M10 11v6m4-6v6"></path></svg>
                            <span>Remove</span>
                        </button>
                    </div>
                </div>
            `;
            const pathInput = item.querySelector('input');
            pathInput.value = value;
            pathInput.title = value;
            libraryPathList.appendChild(item);
            updateLibraryPathRemoveButtons();
            refreshAutoImportDestinationOptions();
            schedulePathValidation(50);
        }

        function updateLibraryPathRemoveButtons() {
            if (!libraryPathList) return;
            const rows = libraryPathList.querySelectorAll('.settings-path-row');
            rows.forEach((row) => {
                const removeButton = row.querySelector('.settings-remove-path-btn');
                if (removeButton) {
                    removeButton.disabled = rows.length <= 1;
                }
            });
        }

        function getLibraryPathValues() {
            if (!libraryPathList) return [];
            const paths = [];
            const seen = new Set();
            libraryPathList.querySelectorAll('input[name="library_paths"]').forEach((input) => {
                const path = input.value.trim();
                const key = path.toLowerCase();
                if (!path || seen.has(key)) return;
                seen.add(key);
                paths.push(path);
            });
            return paths;
        }

        function refreshAutoImportDestinationOptions() {
            if (!autoImportDestinationRoot) return;
            const selectedValue = autoImportDestinationRoot.value;
            const paths = getLibraryPathValues();
            autoImportDestinationRoot.innerHTML = '';

            if (!paths.length) {
                autoImportDestinationRoot.appendChild(new Option('Add anime library folder first', '', true, true));
                return;
            }

            autoImportDestinationRoot.appendChild(new Option('Choose destination...', ''));
            paths.forEach((path) => {
                autoImportDestinationRoot.appendChild(new Option(path, path));
            });
            autoImportDestinationRoot.value = paths.includes(selectedValue) ? selectedValue : '';
        }

        let validatePathsTimeout = null;
        function schedulePathValidation(delay = 400) {
            if (validatePathsTimeout) clearTimeout(validatePathsTimeout);
            validatePathsTimeout = setTimeout(() => {
                validateAllConfiguredPaths();
            }, delay);
        }

        function renderPathFeedback(container, info) {
            if (!container) return;
            container.dataset.validated = '1';

            if (!info || info.status === 'empty' || !info.path) {
                container.innerHTML = '';
                delete container.dataset.validated;
                return;
            }

            let iconSvg = '';
            let statusClass = 'is-valid';
            let mainBadge = 'Verified';
            let bodyText = (info.status === 'valid' && info.count_label) ? info.count_label : (info.message || '');
            let warningHtml = '';

            if (info.status === 'not_found') {
                statusClass = 'is-invalid';
                mainBadge = 'Not Found';
                iconSvg = SVG_ICONS.crossCircle;
                bodyText = 'Folder not found on disk or drive is not connected.';
            } else if (info.status === 'not_dir') {
                statusClass = 'is-invalid';
                mainBadge = 'Not a Folder';
                iconSvg = SVG_ICONS.infoCircle;
                bodyText = 'This path points to a file, not a folder.';
            } else if (info.status === 'unreadable') {
                statusClass = 'is-invalid';
                mainBadge = 'Access Denied';
                iconSvg = SVG_ICONS.infoCircle;
            } else {
                iconSvg = SVG_ICONS.check;
                mainBadge = 'Verified';
            }

            if (info.is_duplicate) {
                statusClass = 'is-warning';
                warningHtml = `<div class="path-warning-pill">${SVG_ICONS.warn} ${escapeHtml(info.warning || 'Warning: This path is listed more than once')}</div>`;
            } else if (info.is_nested) {
                statusClass = 'is-warning';
                warningHtml = `<div class="path-warning-pill">${SVG_ICONS.warn} ${escapeHtml(info.warning || 'Warning: Nested folder detected')}</div>`;
            }

            container.innerHTML = `
                <div class="path-feedback-card ${statusClass}">
                    <div class="path-feedback-main">
                        <span class="path-badge ${statusClass}">${iconSvg} ${mainBadge}</span>
                        <span class="path-feedback-detail" title="${escapeHtml(bodyText)}">${escapeHtml(bodyText)}</span>
                    </div>
                    ${warningHtml}
                </div>
            `;
        }

        function updateLibraryDiskSummary(results) {
            const summaryEl = document.getElementById('libraryDiskSummary');
            const fillEl = document.getElementById('libraryDiskBarFill');
            const textEl = document.getElementById('libraryDiskText');
            if (!summaryEl || !fillEl || !textEl) return;

            const valid = (Array.isArray(results) ? results : []).find((r) => r && r.status === 'valid' && Number(r.total_gb) > 0);
            if (!valid) {
                summaryEl.hidden = true;
                return;
            }
            const usedPct = Math.max(0, Math.min(100, Number(valid.used_pct) || 0));
            fillEl.style.width = `${usedPct}%`;
            fillEl.classList.toggle('is-high-usage', usedPct > 85);
            textEl.textContent = valid.free_label ? `${valid.free_label} (${usedPct}% used)` : `${usedPct}% disk used`;
            summaryEl.hidden = false;
        }

        async function validateAllConfiguredPaths() {
            const libraryInputs = Array.from(document.querySelectorAll('#libraryPathList input[name="library_paths"]'));
            const movieInput = document.getElementById('movie_path');
            const libraryPaths = libraryInputs.map((input) => input.value.trim());
            const moviePath = movieInput ? movieInput.value.trim() : '';

            libraryInputs.forEach((input) => {
                const feedbackEl = input.closest('.settings-path-item')?.querySelector('.settings-path-feedback')
                    || document.getElementById(`${input.id}_feedback`);
                if (!feedbackEl) return;
                if (input.value.trim()) {
                    if (!feedbackEl.dataset.validated) {
                        feedbackEl.innerHTML = '<span class="path-status is-checking"><span class="path-spinner"></span> Checking folder...</span>';
                    }
                } else {
                    feedbackEl.innerHTML = '';
                    delete feedbackEl.dataset.validated;
                }
            });

            if (movieInput) {
                const movieFeedback = document.getElementById('movie_path_feedback');
                if (movieFeedback) {
                    if (moviePath) {
                        if (!movieFeedback.dataset.validated) {
                            movieFeedback.innerHTML = '<span class="path-status is-checking"><span class="path-spinner"></span> Checking folder...</span>';
                        }
                    } else {
                        movieFeedback.innerHTML = '';
                        delete movieFeedback.dataset.validated;
                    }
                }
            }

            if (validateLibraryPathsBtn) {
                validateLibraryPathsBtn.disabled = true;
                validateLibraryPathsBtn.innerHTML = '<span class="path-spinner"></span> Checking...';
            }

            try {
                const actionToken = getSettingsActionToken();
                const response = await fetch('/api/settings/validate-paths', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-AniBase-Action-Token': actionToken,
                        'X-Action-Token': actionToken,
                    },
                    body: JSON.stringify({
                        library_paths: libraryPaths,
                        movie_path: moviePath,
                    }),
                });

                if (!response.ok) return;
                const data = await response.json();
                if (!data.ok) return;

                if (Array.isArray(data.library_results)) {
                    data.library_results.forEach((res, i) => {
                        const input = libraryInputs[i];
                        if (!input) return;
                        const feedbackEl = input.closest('.settings-path-item')?.querySelector('.settings-path-feedback')
                            || document.getElementById(`${input.id}_feedback`);
                        if (!feedbackEl) return;
                        renderPathFeedback(feedbackEl, res, false);
                    });
                    updateLibraryDiskSummary(data.library_results);
                }

                if (movieInput && data.movie_result) {
                    const movieFeedback = document.getElementById('movie_path_feedback');
                    if (movieFeedback) {
                        renderPathFeedback(movieFeedback, data.movie_result, true);
                    }
                }
            } catch (err) {
                console.error('Failed to validate library paths:', err);
            } finally {
                if (validateLibraryPathsBtn) {
                    validateLibraryPathsBtn.disabled = false;
                    validateLibraryPathsBtn.textContent = 'Check Paths';
                }
            }
        }

        if (validateLibraryPathsBtn) {
            validateLibraryPathsBtn.addEventListener('click', validateAllConfiguredPaths);
        }

        if (addLibraryPath) {
            addLibraryPath.addEventListener('click', () => createLibraryPathRow());
        }

        if (libraryPathList) {
            libraryPathList.addEventListener('click', (event) => {
                const removeButton = event.target.closest('.settings-remove-path-btn');
                if (!removeButton) return;

                const items = libraryPathList.querySelectorAll('.settings-path-item, .settings-path-row');
                if (items.length <= 1) {
                    const input = items[0]?.querySelector('input');
                    if (input) {
                        input.value = '';
                        input.title = '';
                    }
                    const feedbackEl = items[0]?.querySelector('.settings-path-feedback');
                    if (feedbackEl) feedbackEl.innerHTML = '';
                    refreshAutoImportDestinationOptions();
                    schedulePathValidation(50);
                    return;
                }

                const itemToRemove = removeButton.closest('.settings-path-item') || removeButton.closest('.settings-path-row');
                itemToRemove?.remove();
                updateLibraryPathRemoveButtons();
                refreshAutoImportDestinationOptions();
                schedulePathValidation(50);
            });

            libraryPathList.addEventListener('input', (event) => {
                if (event.target.matches('input[name="library_paths"]')) {
                    refreshAutoImportDestinationOptions();
                    schedulePathValidation(400);
                }
            });

            updateLibraryPathRemoveButtons();
            refreshAutoImportDestinationOptions();
        }

        if (moviePathInput) {
            moviePathInput.addEventListener('input', () => schedulePathValidation(400));
        }

        // Playback: Auto-Detect Player
        const autoDetectPlayerBtn = document.getElementById('autoDetectPlayerBtn');
        const vlcPathInput = document.getElementById('vlc_path');
        const vlcPathFeedback = document.getElementById('vlc_path_feedback');
        const detectedPlayersList = document.getElementById('detectedPlayersList');

        async function checkPlayerPathStatus() {
            if (!vlcPathInput || !vlcPathFeedback) return;
            const val = vlcPathInput.value.trim();
            if (!val) {
                vlcPathFeedback.innerHTML = '<span class="path-status path-status--muted">Browser playback in use.</span>';
                return;
            }

            try {
                const actionToken = getSettingsActionToken();
                const res = await fetch('/api/settings/validate-path', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-AniBase-Action-Token': actionToken,
                        'X-Action-Token': actionToken,
                    },
                    body: JSON.stringify({ path: val, is_movie: false }),
                });
                const data = await res.json();
                if (data.exists && !data.is_dir) {
                    vlcPathFeedback.innerHTML = `
                        <div class="path-feedback-card is-valid">
                            <div class="path-feedback-main">
                                <span class="path-badge is-valid">${SVG_ICONS.check} Verified</span>
                                <span class="path-feedback-detail">Player ready.</span>
                            </div>
                        </div>
                    `;
                } else if (data.is_dir) {
                    vlcPathFeedback.innerHTML = `
                        <div class="path-feedback-card is-invalid">
                            <div class="path-feedback-main">
                                <span class="path-badge is-invalid">${SVG_ICONS.crossCircle} Folder</span>
                                <span class="path-feedback-detail">Choose an executable, not a folder.</span>
                            </div>
                        </div>
                    `;
                } else {
                    vlcPathFeedback.innerHTML = `
                        <div class="path-feedback-card is-invalid">
                            <div class="path-feedback-main">
                                <span class="path-badge is-invalid">${SVG_ICONS.crossCircle} Not Found</span>
                                <span class="path-feedback-detail">Player not found.</span>
                            </div>
                        </div>
                    `;
                }
            } catch (e) {
                console.error('Error validating player path:', e);
            }
        }

        if (vlcPathInput) {
            vlcPathInput.addEventListener('input', () => setTimeout(checkPlayerPathStatus, 300));
            setTimeout(checkPlayerPathStatus, 250);
        }

        // Playback: Screenshot Folder Validation
        const screenshotFolderInput = document.getElementById('screenshot_folder');
        const screenshotFolderFeedback = document.getElementById('screenshot_folder_feedback');

        async function checkScreenshotFolderStatus() {
            if (!screenshotFolderInput || !screenshotFolderFeedback) return;
            const val = screenshotFolderInput.value.trim();
            if (!val) {
                screenshotFolderFeedback.innerHTML = '<span class="path-status path-status--muted">Default Pictures folder in use.</span>';
                return;
            }
            try {
                const actionToken = getSettingsActionToken();
                const res = await fetch('/api/settings/validate-path', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-AniBase-Action-Token': actionToken,
                        'X-Action-Token': actionToken,
                    },
                    body: JSON.stringify({ path: val, is_movie: false }),
                });
                const data = await res.json();
                if (data.exists && data.is_dir) {
                    screenshotFolderFeedback.innerHTML = `
                        <div class="path-feedback-card is-valid">
                            <div class="path-feedback-main">
                                <span class="path-badge is-valid">${SVG_ICONS.check} Verified</span>
                                <span class="path-feedback-detail">Folder ready.</span>
                            </div>
                        </div>
                    `;
                } else if (data.exists && !data.is_dir) {
                    screenshotFolderFeedback.innerHTML = `
                        <div class="path-feedback-card is-invalid">
                            <div class="path-feedback-main">
                                <span class="path-badge is-invalid">${SVG_ICONS.crossCircle} File</span>
                                <span class="path-feedback-detail">Choose a folder, not a file.</span>
                            </div>
                        </div>
                    `;
                } else {
                    screenshotFolderFeedback.innerHTML = `
                        <div class="path-feedback-card is-invalid">
                            <div class="path-feedback-main">
                                <span class="path-badge is-invalid">${SVG_ICONS.crossCircle} Not Found</span>
                                <span class="path-feedback-detail">Folder not found.</span>
                            </div>
                        </div>
                    `;
                }
            } catch (e) {
                console.error('Error validating screenshot folder:', e);
            }
        }

        if (screenshotFolderInput) {
            let ssTimer = null;
            const scheduleSsCheck = () => {
                clearTimeout(ssTimer);
                ssTimer = setTimeout(checkScreenshotFolderStatus, 300);
            };
            screenshotFolderInput.addEventListener('input', scheduleSsCheck);
            screenshotFolderInput.addEventListener('change', scheduleSsCheck);
            setTimeout(checkScreenshotFolderStatus, 260);
        }

        if (autoDetectPlayerBtn) {
            const defaultDetectHtml = autoDetectPlayerBtn.innerHTML;
            autoDetectPlayerBtn.addEventListener('click', async () => {
                autoDetectPlayerBtn.disabled = true;
                autoDetectPlayerBtn.innerHTML = '<span class="path-spinner"></span> Scanning...';
                if (detectedPlayersList) detectedPlayersList.hidden = true;

                try {
                    const res = await fetch('/api/settings/detect-players');
                    const data = await res.json();

                    if (data.ok && Array.isArray(data.players) && data.players.length > 0) {
                        let html = '<div class="detected-players-box"><strong class="detected-players-heading">Select Detected Player:</strong><div class="detected-player-pills">';
                        data.players.forEach((p) => {
                            html += `
                                <button type="button" class="detected-player-pill" data-player-path="${escapeHtml(p.path)}">
                                    <strong>${escapeHtml(p.name)}</strong>
                                    <span>${escapeHtml(p.path)}</span>
                                </button>
                            `;
                        });
                        html += '</div></div>';
                        if (detectedPlayersList) {
                            detectedPlayersList.innerHTML = html;
                            detectedPlayersList.hidden = false;
                        }

                        if (vlcPathInput && !vlcPathInput.value.trim()) {
                            vlcPathInput.value = data.players[0].path;
                            vlcPathInput.title = vlcPathInput.value;
                            vlcPathInput.dispatchEvent(new Event('input', { bubbles: true }));
                            vlcPathInput.dispatchEvent(new Event('change', { bubbles: true }));
                            checkPlayerPathStatus();
                        }
                    } else if (detectedPlayersList) {
                        detectedPlayersList.innerHTML = `
                            <div class="path-feedback-card is-warning">
                                <div class="path-feedback-main">
                                    <span class="path-badge is-warning">Info</span>
                                    <span class="path-feedback-detail">No external media player installation found in standard folders. Enter the path manually or use Browse File.</span>
                                </div>
                            </div>
                        `;
                        detectedPlayersList.hidden = false;
                    }
                } catch (err) {
                    console.error('Failed to auto-detect players:', err);
                } finally {
                    autoDetectPlayerBtn.disabled = false;
                    autoDetectPlayerBtn.innerHTML = defaultDetectHtml || `${SVG_ICONS.bolt} <span>Auto-Detect Player</span>`;
                }
            });
        }

        if (detectedPlayersList) {
            detectedPlayersList.addEventListener('click', (e) => {
                const pill = e.target.closest('.detected-player-pill');
                if (pill && vlcPathInput) {
                    vlcPathInput.value = pill.dataset.playerPath;
                    vlcPathInput.title = vlcPathInput.value;
                    vlcPathInput.dispatchEvent(new Event('input', { bubbles: true }));
                    vlcPathInput.dispatchEvent(new Event('change', { bubbles: true }));
                    checkPlayerPathStatus();
                    detectedPlayersList.querySelectorAll('.detected-player-pill').forEach((el) => el.classList.remove('selected'));
                    pill.classList.add('selected');
                }
            });
        }

        schedulePathValidation(150);

        // Auto-Import Mappings + Searchable Anime Folder Combobox
        const autoImportAnimeFolders = (() => {
            const el = document.getElementById('autoImportAnimeFoldersData');
            if (!el) return [];
            try {
                const parsed = JSON.parse(el.textContent || '[]');
                return Array.isArray(parsed)
                    ? parsed.filter((name) => typeof name === 'string' && name.trim()).sort((a, b) => a.localeCompare(b, undefined, { sensitivity: 'base' }))
                    : [];
            } catch (_) {
                return [];
            }
        })();

        let comboMenu = null;
        let comboActiveInput = null;
        let comboMatches = [];
        let comboActiveIndex = -1;

        function ensureComboMenu() {
            if (comboMenu) return comboMenu;
            comboMenu = document.createElement('div');
            comboMenu.id = 'aiFolderComboMenu';
            comboMenu.className = 'ai-folder-combo-menu';
            comboMenu.setAttribute('role', 'listbox');
            comboMenu.hidden = true;
            document.body.appendChild(comboMenu);

            comboMenu.addEventListener('mousedown', (event) => {
                // Prevent input blur before option selection
                event.preventDefault();
            });
            comboMenu.addEventListener('click', (event) => {
                const opt = event.target.closest('.ai-folder-combo-option[data-folder-name]');
                if (!opt || !comboActiveInput) return;
                selectComboValue(opt.dataset.folderName || '');
            });
            return comboMenu;
        }

        function positionComboMenu() {
            if (!comboMenu || !comboActiveInput || comboMenu.hidden) return;
            const rect = comboActiveInput.getBoundingClientRect();
            const spaceBelow = window.innerHeight - rect.bottom - 12;
            const spaceAbove = rect.top - 12;
            const menuMaxH = Math.min(260, Math.max(140, spaceBelow >= 180 ? spaceBelow : spaceAbove));
            comboMenu.style.width = `${Math.round(rect.width)}px`;
            comboMenu.style.left = `${Math.round(rect.left)}px`;
            comboMenu.style.maxHeight = `${Math.round(menuMaxH)}px`;
            if (spaceBelow >= 180 || spaceBelow >= spaceAbove) {
                comboMenu.style.top = `${Math.round(rect.bottom + 6)}px`;
                comboMenu.style.bottom = 'auto';
            } else {
                comboMenu.style.top = 'auto';
                comboMenu.style.bottom = `${Math.round(window.innerHeight - rect.top + 6)}px`;
            }
        }

        function closeComboMenu() {
            if (comboActiveInput) {
                comboActiveInput.setAttribute('aria-expanded', 'false');
                comboActiveInput.closest('.ai-folder-combo')?.classList.remove('is-open');
            }
            if (comboMenu) {
                comboMenu.hidden = true;
                comboMenu.innerHTML = '';
            }
            comboActiveInput = null;
            comboMatches = [];
            comboActiveIndex = -1;
        }

        function selectComboValue(value) {
            if (!comboActiveInput) return;
            const input = comboActiveInput;
            input.value = value;
            input.dispatchEvent(new Event('input', { bubbles: true }));
            input.dispatchEvent(new Event('change', { bubbles: true }));
            closeComboMenu();
        }

        function renderComboOptions(query) {
            const menu = ensureComboMenu();
            const q = String(query || '').trim().toLowerCase();
            if (!q) {
                comboMatches = autoImportAnimeFolders.slice();
            } else {
                const starts = [];
                const contains = [];
                for (const name of autoImportAnimeFolders) {
                    const lower = name.toLowerCase();
                    if (lower.startsWith(q)) starts.push(name);
                    else if (lower.includes(q)) contains.push(name);
                }
                comboMatches = starts.concat(contains);
            }

            const currentVal = comboActiveInput ? comboActiveInput.value.trim() : '';
            comboActiveIndex = comboMatches.length ? 0 : -1;
            menu.innerHTML = '';

            if (!autoImportAnimeFolders.length) {
                const empty = document.createElement('div');
                empty.className = 'ai-folder-combo-empty';
                empty.textContent = 'No anime folders detected in library yet.';
                menu.appendChild(empty);
                return;
            }

            if (!comboMatches.length) {
                const empty = document.createElement('div');
                empty.className = 'ai-folder-combo-empty';
                empty.textContent = 'No matching library folder — keep typing to use a custom name.';
                menu.appendChild(empty);
                return;
            }

            const frag = document.createDocumentFragment();
            comboMatches.forEach((name, idx) => {
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.className = 'ai-folder-combo-option' + (idx === comboActiveIndex ? ' is-active' : '') + (name === currentVal ? ' is-selected' : '');
                btn.setAttribute('role', 'option');
                btn.setAttribute('aria-selected', name === currentVal ? 'true' : 'false');
                btn.dataset.folderName = name;

                const label = document.createElement('span');
                label.className = 'ai-folder-combo-label';
                label.textContent = name;
                label.title = name;
                btn.appendChild(label);

                if (name === currentVal) {
                    const check = document.createElement('span');
                    check.className = 'ai-folder-combo-check';
                    check.setAttribute('aria-hidden', 'true');
                    check.innerHTML = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>';
                    btn.appendChild(check);
                }
                frag.appendChild(btn);
            });
            menu.appendChild(frag);
        }

        function updateComboHighlight(nextIndex) {
            if (!comboMenu || !comboMatches.length) return;
            comboActiveIndex = ((nextIndex % comboMatches.length) + comboMatches.length) % comboMatches.length;
            const opts = comboMenu.querySelectorAll('.ai-folder-combo-option');
            opts.forEach((opt, i) => {
                const active = i === comboActiveIndex;
                opt.classList.toggle('is-active', active);
                if (active) opt.scrollIntoView({ block: 'nearest' });
            });
        }

        function openComboMenu(input, { showAll = false } = {}) {
            if (!input) return;
            if (comboActiveInput && comboActiveInput !== input) {
                comboActiveInput.setAttribute('aria-expanded', 'false');
                comboActiveInput.closest('.ai-folder-combo')?.classList.remove('is-open');
            }
            comboActiveInput = input;
            input.setAttribute('aria-expanded', 'true');
            input.closest('.ai-folder-combo')?.classList.add('is-open');
            const menu = ensureComboMenu();
            renderComboOptions(showAll ? '' : input.value);
            menu.hidden = false;
            positionComboMenu();
        }

        function updateAutoImportMappingRemoveButtons() {
            if (!autoImportMappingList) return;
            const rows = autoImportMappingList.querySelectorAll('.auto-import-mapping-row');
            rows.forEach((row) => {
                const removeButton = row.querySelector('.auto-import-remove-mapping');
                if (removeButton) {
                    removeButton.disabled = rows.length <= 1;
                }
            });
        }

        function createAutoImportMappingRow() {
            if (!autoImportMappingList) return;
            const row = document.createElement('div');
            row.className = 'auto-import-mapping-row';
            row.innerHTML = `
                <div class="settings-field">
                    <input class="settings-input" type="text" name="auto_import_mapping_source" autocomplete="off" aria-label="Name in downloaded file" placeholder="Example: Hokori">
                </div>
                <div class="settings-field ai-folder-combo">
                    <input class="settings-input ai-folder-combo-input" type="text" name="auto_import_mapping_target" autocomplete="off" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-label="Anime folder name" placeholder="Choose or search anime folder...">
                    <button type="button" class="ai-folder-combo-toggle" tabindex="-1" aria-label="Toggle anime folder list">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"></polyline></svg>
                    </button>
                </div>
                <button class="settings-remove-path-btn auto-import-remove-mapping" type="button">
                    <svg class="settings-remove-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"></path><path d="M8 6V4h8v2"></path><path d="m19 6-1 14H6L5 6"></path><path d="M10 11v6m4-6v6"></path></svg>
                    <span>Remove</span>
                </button>
            `;
            autoImportMappingList.appendChild(row);
            updateAutoImportMappingRemoveButtons();
            row.querySelector('input[name="auto_import_mapping_source"]')?.focus();
        }

        if (addAutoImportMapping) {
            addAutoImportMapping.addEventListener('click', createAutoImportMappingRow);
        }

        if (autoImportMappingList) {
            autoImportMappingList.addEventListener('click', (event) => {
                const toggleBtn = event.target.closest('.ai-folder-combo-toggle');
                if (toggleBtn) {
                    const input = toggleBtn.closest('.ai-folder-combo')?.querySelector('.ai-folder-combo-input');
                    if (input) {
                        if (comboActiveInput === input && comboMenu && !comboMenu.hidden) {
                            closeComboMenu();
                        } else {
                            input.focus();
                            openComboMenu(input, { showAll: true });
                        }
                    }
                    return;
                }

                const removeButton = event.target.closest('.auto-import-remove-mapping');
                if (!removeButton) return;

                if (comboActiveInput && removeButton.closest('.auto-import-mapping-row')?.contains(comboActiveInput)) {
                    closeComboMenu();
                }

                const rows = autoImportMappingList.querySelectorAll('.auto-import-mapping-row');
                if (rows.length <= 1) {
                    rows[0]?.querySelectorAll('input').forEach((input) => {
                        input.value = '';
                    });
                    return;
                }

                removeButton.closest('.auto-import-mapping-row')?.remove();
                updateAutoImportMappingRemoveButtons();
            });

            autoImportMappingList.addEventListener('focusin', (event) => {
                const input = event.target.closest('.ai-folder-combo-input');
                if (input) openComboMenu(input, { showAll: !input.value.trim() });
            });

            autoImportMappingList.addEventListener('input', (event) => {
                const input = event.target.closest('.ai-folder-combo-input');
                if (input) openComboMenu(input, { showAll: false });
            });

            autoImportMappingList.addEventListener('keydown', (event) => {
                const input = event.target.closest('.ai-folder-combo-input');
                if (!input) return;
                if (event.key === 'ArrowDown') {
                    event.preventDefault();
                    if (!comboMenu || comboMenu.hidden || comboActiveInput !== input) {
                        openComboMenu(input, { showAll: false });
                    } else {
                        updateComboHighlight(comboActiveIndex + 1);
                    }
                } else if (event.key === 'ArrowUp') {
                    event.preventDefault();
                    if (!comboMenu || comboMenu.hidden || comboActiveInput !== input) {
                        openComboMenu(input, { showAll: false });
                    } else {
                        updateComboHighlight(comboActiveIndex - 1);
                    }
                } else if (event.key === 'Enter') {
                    if (comboMenu && !comboMenu.hidden && comboActiveInput === input && comboActiveIndex >= 0 && comboMatches[comboActiveIndex]) {
                        event.preventDefault();
                        selectComboValue(comboMatches[comboActiveIndex]);
                    }
                } else if (event.key === 'Escape') {
                    if (comboMenu && !comboMenu.hidden) {
                        event.preventDefault();
                        closeComboMenu();
                    }
                } else if (event.key === 'Tab') {
                    closeComboMenu();
                }
            });

            document.addEventListener('mousedown', (event) => {
                if (!comboActiveInput || !comboMenu || comboMenu.hidden) return;
                if (comboMenu.contains(event.target) || comboActiveInput.closest('.ai-folder-combo')?.contains(event.target)) {
                    return;
                }
                closeComboMenu();
            });

            window.addEventListener('resize', positionComboMenu);
            window.addEventListener('scroll', positionComboMenu, true);

            updateAutoImportMappingRemoveButtons();
        }

        // Native File/Folder Picker
        document.addEventListener('click', async (event) => {
            const button = event.target.closest('.settings-browse-btn[data-picker][data-target]');
            if (!button) return;

            const target = document.getElementById(button.dataset.target);
            const endpoint = button.dataset.picker === 'file' ? '/settings/pick-file' : '/settings/pick-folder';
            const originalText = button.textContent;

            showPickerMessage('', false);
            button.disabled = true;
            button.textContent = 'Opening...';

            const actionToken = getSettingsActionToken();
            try {
                const response = await fetch(endpoint, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-AniBase-Action-Token': actionToken,
                        'X-Action-Token': actionToken,
                    },
                    body: JSON.stringify({ action_token: actionToken }),
                });
                const data = await response.json().catch(() => ({}));

                if (!response.ok || data.error) {
                    showPickerMessage(data.message || 'Unable to open picker. You can still type the path manually.', true);
                    return;
                }

                if (data.path && target) {
                    target.value = data.path;
                    target.dispatchEvent(new Event('input', { bubbles: true }));
                    if (target.name === 'library_paths') {
                        refreshAutoImportDestinationOptions();
                    }
                }
            } catch (_error) {
                showPickerMessage('Unable to open picker. You can still type the path manually.', true);
            } finally {
                button.disabled = false;
                button.textContent = originalText;
            }
        });

        // Live Theme Preview
        themeInputs.forEach((input) => {
            input.addEventListener('change', function () {
                if (this.checked) {
                    document.documentElement.dataset.theme = this.value || 'dark-blue';
                    updateSettingsHeaderStats();
                }
            });
        });

        // Auto-Import Unmatched Resolution & Dismiss
        function updateAutoImportPreview(select) {
            const row = select.closest('.auto-import-unmatched-row');
            const preview = row ? row.querySelector('[data-auto-import-preview]') : null;
            const selected = select.selectedOptions && select.selectedOptions[0];
            const source = select.dataset.previewSource || select.dataset.sourcePath || '';
            const targetPath = selected ? selected.dataset.targetPath : '';

            if (preview) {
                preview.textContent = `${source} \u2192 ${targetPath || 'Choose a target anime folder'}`;
            }
        }

        autoImportSelects.forEach((select) => {
            updateAutoImportPreview(select);
            select.addEventListener('change', () => updateAutoImportPreview(select));
        });

        autoImportResolveButtons.forEach((button) => {
            button.addEventListener('click', async function () {
                const row = this.closest('.auto-import-unmatched-row');
                const select = row ? row.querySelector('.auto-import-target-select') : null;
                const mapCheck = row ? row.querySelector('.auto-import-map-check input') : null;

                if (!select || !select.value) {
                    showPickerMessage('Please select a destination anime folder first.', true);
                    if (select) select.focus();
                    return;
                }

                const sourcePath = this.dataset.sourcePath || select.dataset.sourcePath || '';
                const targetAnime = select.value;
                const addMapping = Boolean(mapCheck && mapCheck.checked);
                const originalText = this.textContent;

                this.disabled = true;
                this.textContent = 'Moving...';
                if (row) row.classList.add('is-busy');

                try {
                    const actionToken = getSettingsActionToken();
                    const formData = new FormData();
                    formData.append('source_path', sourcePath);
                    formData.append('target_anime', targetAnime);
                    if (addMapping) formData.append('add_mapping', '1');
                    formData.append('action_token', actionToken);

                    const response = await fetch('/settings/auto-import/resolve', {
                        method: 'POST',
                        headers: {
                            'Accept': 'application/json',
                            'X-AniBase-Action-Token': actionToken,
                            'X-Action-Token': actionToken,
                        },
                        body: formData,
                    });

                    const data = await response.json().catch(() => ({}));
                    if (!response.ok || data.ok === false) {
                        throw new Error(data.message || data.error || 'Failed to move file');
                    }

                    if (row) {
                        row.classList.add('is-resolved');
                        this.textContent = 'Moved!';

                        const recentPanels = document.querySelectorAll('.auto-import-results-grid .auto-import-result-panel');
                        if (recentPanels.length > 0) {
                            const recentPanel = recentPanels[0];
                            let recentList = recentPanel.querySelector('.auto-import-list');
                            const recentEmpty = recentPanel.querySelector('.auto-import-empty');
                            if (recentEmpty) recentEmpty.remove();

                            if (!recentList) {
                                recentList = document.createElement('div');
                                recentList.className = 'auto-import-list';
                                recentPanel.appendChild(recentList);
                            }

                            const newRow = document.createElement('div');
                            newRow.className = 'auto-import-row is-entering';
                            const importedFilename = data.filename || sourcePath.split(/[/\\]/).pop();
                            const importedTarget = `download \u2192 ${targetAnime}`;
                            newRow.innerHTML = `
                                <div>
                                    <strong title="${escapeHtml(importedFilename)}">${escapeHtml(importedFilename)}</strong>
                                    <small title="${escapeHtml(importedTarget)}">download &rarr; ${escapeHtml(targetAnime)}</small>
                                </div>
                                <span class="auto-import-pill is-valid">Moved</span>
                            `;
                            recentList.insertBefore(newRow, recentList.firstChild);
                        }

                        setTimeout(() => {
                            row.classList.add('is-dismissing');
                            setTimeout(() => {
                                const list = row.closest('.auto-import-list');
                                row.remove();
                                if (list && list.querySelectorAll('.auto-import-unmatched-row').length === 0) {
                                    const panel = list.closest('.auto-import-result-panel');
                                    list.remove();
                                    if (panel && !panel.querySelector('.auto-import-empty')) {
                                        const empty = document.createElement('div');
                                        empty.className = 'auto-import-empty';
                                        empty.textContent = 'No unmatched files.';
                                        panel.appendChild(empty);
                                    }
                                    const clearBtn = document.getElementById('autoImportClearAllBtn');
                                    if (clearBtn) clearBtn.remove();
                                }
                            }, 320);
                        }, 400);
                    }
                } catch (err) {
                    console.error('Failed to resolve auto-import file:', err);
                    showPickerMessage(err.message || 'Failed to move file. Please try again.', true);
                    this.disabled = false;
                    this.textContent = originalText;
                    if (row) row.classList.remove('is-busy', 'is-resolved');
                }
            });
        });

        if (autoImportClearAllBtn) {
            autoImportClearAllBtn.addEventListener('click', async function () {
                const panel = this.closest('.auto-import-result-panel');
                const list = panel ? panel.querySelector('.auto-import-list') : null;
                const itemCount = list ? list.querySelectorAll('.auto-import-unmatched-row').length : 0;

                const ok = window.AniBaseUI
                    ? await window.AniBaseUI.confirm(
                        `Clear all ${itemCount} unmatched file${itemCount === 1 ? '' : 's'} from the list?\n\nFiles will not be deleted from disk.`,
                        { title: 'Clear Unmatched List', confirmText: 'Clear All', danger: true }
                    )
                    : false;
                if (!ok) {
                    return;
                }

                const originalText = this.textContent;
                this.disabled = true;
                this.textContent = 'Clearing...';

                try {
                    const actionToken = getSettingsActionToken();
                    const formData = new FormData();
                    formData.append('action_token', actionToken);

                    const response = await fetch('/settings/auto-import/dismiss-all', {
                        method: 'POST',
                        headers: {
                            'Accept': 'application/json',
                            'X-AniBase-Action-Token': actionToken,
                            'X-Action-Token': actionToken,
                        },
                        body: formData,
                    });
                    const data = await response.json().catch(() => ({}));

                    if (!response.ok || data.ok === false) {
                        throw new Error('Clear unmatched list failed');
                    }

                    if (list) {
                        list.classList.add('is-dismissing');
                        window.setTimeout(() => {
                            list.remove();
                            if (panel && !panel.querySelector('.auto-import-empty')) {
                                const empty = document.createElement('div');
                                empty.className = 'auto-import-empty';
                                empty.textContent = 'No unmatched files.';
                                panel.appendChild(empty);
                            }
                        }, 300);
                    }
                    this.remove();
                } catch (_error) {
                    showPickerMessage('Failed to clear unmatched files. Try again.', true);
                    this.disabled = false;
                    this.textContent = originalText;
                }
            });
        }

        document.addEventListener('click', async (event) => {
            const btn = event.target.closest('.auto-import-dismiss-btn');
            if (!btn) return;

            const sourcePath = btn.dataset.sourcePath || '';
            if (!sourcePath) return;

            const row = btn.closest('.auto-import-unmatched-row');
            const filename = row?.querySelector('.auto-import-unmatched-main strong')?.textContent.trim() || 'file';
            const ok = window.AniBaseUI
                ? await window.AniBaseUI.confirm(
                    `Remove "${filename}" from the unmatched list?\n\nThe file will not be deleted from disk.`,
                    { title: 'Remove Unmatched Entry', confirmText: 'Remove', danger: true }
                )
                : false;
            if (!ok) {
                return;
            }

            btn.disabled = true;
            btn.classList.add('is-busy');

            try {
                const actionToken = getSettingsActionToken();
                const formData = new FormData();
                formData.append('source_path', sourcePath);
                formData.append('action_token', actionToken);

                const response = await fetch('/settings/auto-import/dismiss', {
                    method: 'POST',
                    headers: {
                        'Accept': 'application/json',
                        'X-AniBase-Action-Token': actionToken,
                        'X-Action-Token': actionToken,
                    },
                    body: formData,
                });

                const data = await response.json().catch(() => ({}));
                if (!response.ok || data.ok === false) {
                    showPickerMessage('Failed to remove. Try again.', true);
                    btn.disabled = false;
                    btn.classList.remove('is-busy');
                    return;
                }

                if (row) {
                    row.classList.add('is-dismissing');
                    setTimeout(() => {
                        const list = row.closest('.auto-import-list');
                        row.remove();
                        if (list && list.querySelectorAll('.auto-import-unmatched-row').length === 0) {
                            const panel = list.closest('.auto-import-result-panel');
                            list.remove();
                            if (panel && !panel.querySelector('.auto-import-empty')) {
                                const empty = document.createElement('div');
                                empty.className = 'auto-import-empty';
                                empty.textContent = 'No unmatched files.';
                                panel.appendChild(empty);
                            }
                        }
                    }, 340);
                }
            } catch (_err) {
                showPickerMessage('Failed to remove. Try again.', true);
                btn.disabled = false;
                btn.classList.remove('is-busy');
            }
        });
    })();

    // =========================================================================
    // 5. Integrations, Desktop Window Reset & GitHub Update Checker
    // =========================================================================
    (function initIntegrationsManager() {
        const copyLanBtn = document.getElementById('btnCopyLanUrl');
        const lanUrlLink = document.getElementById('lanUrlLink');
        const lanCopyFeedback = document.getElementById('lanCopyFeedback');
        const lanToggle = document.getElementById('lan_access_enabled');
        const lanHelperCard = document.getElementById('lanHelperCard');
        const lanStatusIndicator = document.getElementById('lanStatusIndicator');
        const lanStatusText = document.getElementById('lanStatusText');
        const lanDisabledNotice = document.getElementById('lanDisabledNotice');
        const lanDisabledMessage = lanDisabledNotice?.querySelector('span');
        const lanRestartNotice = document.getElementById('lanRestartNotice');
        const initialLanEnabled = Boolean(lanToggle?.checked);
        let lanCopyFeedbackTimeout = null;

        function showLanCopyFeedback(message, icon) {
            if (!lanCopyFeedback) return;
            lanCopyFeedback.innerHTML = `${icon}<span>${escapeHtml(message)}</span>`;
            lanCopyFeedback.hidden = false;
            if (lanCopyFeedbackTimeout) clearTimeout(lanCopyFeedbackTimeout);
            lanCopyFeedbackTimeout = setTimeout(() => {
                lanCopyFeedback.hidden = true;
                lanCopyFeedback.textContent = '';
            }, 2000);
        }

        if (copyLanBtn && lanUrlLink) {
            copyLanBtn.addEventListener('click', async () => {
                const urlToCopy = lanUrlLink.textContent.trim();
                if (!urlToCopy) return;
                try {
                    await navigator.clipboard.writeText(urlToCopy);
                    copyLanBtn.classList.add('copied');
                    showLanCopyFeedback('Copied', SVG_ICONS.check);
                    setTimeout(() => copyLanBtn.classList.remove('copied'), 2000);
                } catch (_err) {
                    window.AniBaseUI?.copyFallback('Copy this LAN URL', urlToCopy);
                    showLanCopyFeedback('Copy the address from the dialog.', SVG_ICONS.infoCircle);
                }
            });
        }

        if (lanToggle) {
            const syncLanAccessState = () => {
                const isEnabled = lanToggle.checked;
                const pendingRestart = isEnabled !== initialLanEnabled;
                if (lanHelperCard) {
                    lanHelperCard.hidden = !isEnabled;
                    lanHelperCard.dataset.lanDisabled = isEnabled ? '0' : '1';
                }
                if (lanDisabledNotice) lanDisabledNotice.hidden = isEnabled;
                if (lanDisabledMessage) {
                    lanDisabledMessage.textContent = !isEnabled && pendingRestart
                        ? 'LAN access is off. Save settings and restart AniBase to apply changes.'
                        : 'LAN access is off.';
                }
                if (lanRestartNotice) lanRestartNotice.hidden = !pendingRestart || !isEnabled;
                if (lanStatusIndicator) {
                    lanStatusIndicator.classList.toggle('lan-status-online', isEnabled && !pendingRestart);
                    lanStatusIndicator.classList.toggle('lan-status-pending', isEnabled && pendingRestart);
                    lanStatusIndicator.classList.toggle('lan-status-offline', !isEnabled);
                }
                if (lanStatusText) {
                    lanStatusText.textContent = pendingRestart ? 'Pending restart' : 'LAN access enabled';
                }
            };
            lanToggle.addEventListener('change', syncLanAccessState);
            syncLanAccessState();
        }

        // Test Discord RPC
        const btnTestDiscord = document.getElementById('btnTestDiscordRpc');
        const discordRpcToggle = document.getElementById('discord_rpc_enabled');
        const discordClientIdInput = document.getElementById('discord_client_id');
        const discordClientIdPreserved = document.getElementById('discordClientIdPreserved');
        const discordClientRow = document.getElementById('discordClientRow');
        const btnUseDefaultDiscordId = document.getElementById('btnUseDefaultDiscordId');
        const discordStatusBadge = document.getElementById('discordRpcStatusBadge');
        const discordStatusDetail = document.getElementById('discordRpcStatusDetail');
        const discordDesktopRequirement = document.getElementById('discordDesktopRequirement');
        const defaultDiscordClientId = discordClientIdInput?.placeholder.trim() || '';
        let discordTestInFlight = false;

        function setDiscordTestState(label, tone, icon, detail, isConnected = false) {
            if (!discordStatusBadge || !discordStatusDetail) return;
            discordStatusBadge.className = `discord-status-badge discord-status-badge--${tone}`;
            discordStatusBadge.innerHTML = `${icon}<span>${escapeHtml(label)}</span>`;
            discordStatusDetail.textContent = detail;
            if (discordDesktopRequirement) discordDesktopRequirement.hidden = isConnected;
        }

        function syncDiscordControls() {
            const enabled = Boolean(discordRpcToggle?.checked);
            const hasCustomId = Boolean(
                discordClientIdInput?.value.trim()
                && discordClientIdInput.value.trim() !== defaultDiscordClientId
            );
            if (discordClientIdInput) discordClientIdInput.disabled = !enabled;
            if (discordClientIdPreserved) {
                discordClientIdPreserved.value = discordClientIdInput?.value.trim() || '';
                discordClientIdPreserved.disabled = enabled;
            }
            if (btnUseDefaultDiscordId) {
                btnUseDefaultDiscordId.hidden = !hasCustomId;
                btnUseDefaultDiscordId.disabled = !enabled;
            }
            if (btnTestDiscord) btnTestDiscord.disabled = !enabled || discordTestInFlight;
            if (discordClientRow) discordClientRow.classList.toggle('is-disabled', !enabled);
        }

        if (discordRpcToggle) {
            discordRpcToggle.addEventListener('change', () => {
                syncDiscordControls();
                setDiscordTestState(
                    'Not tested',
                    'neutral',
                    SVG_ICONS.infoCircle,
                    discordRpcToggle.checked
                        ? 'Test the connection to check this Client ID.'
                        : 'Enable Discord RPC to test the connection.'
                );
            });
        }

        if (discordClientIdInput) {
            discordClientIdInput.addEventListener('input', () => {
                syncDiscordControls();
                if (discordRpcToggle?.checked) {
                    setDiscordTestState(
                        'Not tested',
                        'neutral',
                        SVG_ICONS.infoCircle,
                        'Test the connection to check this Client ID.'
                    );
                }
            });
        }

        if (btnUseDefaultDiscordId && discordClientIdInput) {
            btnUseDefaultDiscordId.addEventListener('click', () => {
                discordClientIdInput.value = '';
                discordClientIdInput.dispatchEvent(new Event('input', { bubbles: true }));
            });
        }

        if (btnTestDiscord) {
            syncDiscordControls();
            btnTestDiscord.addEventListener('click', async () => {
                discordTestInFlight = true;
                syncDiscordControls();
                setDiscordTestState(
                    'Testing...',
                    'loading',
                    '<span class="path-spinner" aria-hidden="true"></span>',
                    'Checking the connection.'
                );

                try {
                    const clientId = discordClientIdInput
                        ? discordClientIdInput.value.trim() || defaultDiscordClientId
                        : defaultDiscordClientId;
                    const actionToken = getSettingsActionToken();
                    const resp = await fetch('/api/settings/test-discord', {
                        method: 'POST',
                        credentials: 'same-origin',
                        headers: {
                            'Content-Type': 'application/json',
                            ...(actionToken ? { 'X-AniBase-Action-Token': actionToken, 'X-Action-Token': actionToken } : {}),
                        },
                        body: JSON.stringify({ client_id: clientId, action_token: actionToken }),
                    });
                    const data = await resp.json();
                    if (!discordRpcToggle?.checked) return;
                    const states = {
                        connected: {
                            label: 'Connected',
                            tone: 'success',
                            icon: SVG_ICONS.check,
                            detail: 'Discord Desktop is running and the Client ID is valid.',
                            connected: true,
                        },
                        discord_not_running: {
                            label: 'Discord not running',
                            tone: 'warning',
                            icon: SVG_ICONS.warn,
                            detail: 'Discord was not detected.',
                        },
                        invalid_id: {
                            label: 'Invalid ID',
                            tone: 'error',
                            icon: SVG_ICONS.crossCircle,
                            detail: 'The Client ID is invalid.',
                        },
                        missing_id: {
                            label: 'Not tested',
                            tone: 'neutral',
                            icon: SVG_ICONS.infoCircle,
                            detail: 'No Client ID was provided.',
                        },
                        missing_dependency: {
                            label: 'Unavailable',
                            tone: 'warning',
                            icon: SVG_ICONS.warn,
                            detail: 'Discord RPC support is unavailable.',
                        },
                        error: {
                            label: 'Connection failed',
                            tone: 'error',
                            icon: SVG_ICONS.crossCircle,
                            detail: 'The connection test failed.',
                        },
                    };
                    const state = states[data.status] || states.error;
                    setDiscordTestState(
                        state.label,
                        state.tone,
                        state.icon,
                        state.detail,
                        Boolean(state.connected)
                    );
                } catch (_err) {
                    if (discordRpcToggle?.checked) {
                        setDiscordTestState(
                            'Connection failed',
                            'error',
                            SVG_ICONS.crossCircle,
                            'Could not reach the Discord test endpoint.'
                        );
                    }
                } finally {
                    discordTestInFlight = false;
                    syncDiscordControls();
                }
            });
        }

        // Desktop Window Reset
        const btnResetWindow = document.getElementById('btnResetWindowSize');
        const desktopResetFeedback = document.getElementById('desktopResetFeedback');

        if (btnResetWindow) {
            btnResetWindow.addEventListener('click', async () => {
                btnResetWindow.disabled = true;
                const originalHtml = btnResetWindow.innerHTML;
                btnResetWindow.innerHTML = '<span class="path-spinner"></span> Resetting...';
                if (desktopResetFeedback) {
                    desktopResetFeedback.hidden = false;
                    desktopResetFeedback.className = 'settings-test-feedback loading';
                    desktopResetFeedback.textContent = 'Resetting desktop window size and position...';
                }

                try {
                    if (window.pywebview && window.pywebview.api && window.pywebview.api.reset_window) {
                        try {
                            await window.pywebview.api.reset_window();
                        } catch (_) {}
                    }

                    const actionToken = getSettingsActionToken();
                    const resp = await fetch('/api/desktop/reset-window', {
                        method: 'POST',
                        credentials: 'same-origin',
                        headers: {
                            'Content-Type': 'application/json',
                            ...(actionToken ? { 'X-AniBase-Action-Token': actionToken, 'X-Action-Token': actionToken } : {}),
                        },
                        body: JSON.stringify({ action_token: actionToken }),
                    });
                    const data = await resp.json();

                    if (desktopResetFeedback) {
                        desktopResetFeedback.className = 'settings-test-feedback success';
                        desktopResetFeedback.innerHTML = `<span class="feedback-inline-icon">${SVG_ICONS.check}</span><strong>Success:</strong> ${escapeHtml(data.message || 'Desktop window size and position reset to 1280x800 centered.')}`;
                        setTimeout(() => {
                            if (desktopResetFeedback) desktopResetFeedback.hidden = true;
                        }, 4000);
                    }
                } catch (_err) {
                    if (desktopResetFeedback) {
                        desktopResetFeedback.className = 'settings-test-feedback error';
                        desktopResetFeedback.textContent = 'Failed to reset desktop window position.';
                    }
                } finally {
                    btnResetWindow.disabled = false;
                    btnResetWindow.innerHTML = originalHtml;
                }
            });
        }

        // GitHub Releases Update Checker & Auto-Installer
        const btnCheckUpdates = document.getElementById('btnCheckUpdates');
        const updateStatusPill = document.getElementById('updateStatusPill');
        const updateStatusLabel = document.getElementById('updateStatusLabel');
        const updateCurrentVersion = document.getElementById('updateCurrentVersion');
        const updateLatestVersion = document.getElementById('updateLatestVersion');
        const updateLastChecked = document.getElementById('updateLastChecked');
        const updateReleaseDetails = document.getElementById('updateReleaseDetails');
        const updateReleaseTitle = document.getElementById('updateReleaseTitle');
        const updateReleaseDate = document.getElementById('updateReleaseDate');
        const updateReleaseNotes = document.getElementById('updateReleaseNotes');
        const updateDownloadLink = document.getElementById('updateDownloadLink');
        const btnInstallUpdate = document.getElementById('btnInstallUpdate');
        const btnInstallUpdateLabel = document.getElementById('btnInstallUpdateLabel');
        const updateAutoNote = document.getElementById('updateAutoNote');
        const updateInstallProgress = document.getElementById('updateInstallProgress');
        const updateProgressLabel = document.getElementById('updateProgressLabel');
        const updateProgressPercent = document.getElementById('updateProgressPercent');
        const updateProgressFill = document.getElementById('updateProgressFill');
        const updateProgressDetail = document.getElementById('updateProgressDetail');
        const btnViewReleases = document.getElementById('btnViewReleases');
        const updateCheckFeedback = document.getElementById('updateCheckFeedback');
        const updateCheckFeedbackMessage = document.getElementById('updateCheckFeedbackMessage');
        const navUpdateBadge = document.getElementById('navUpdateBadge');
        const fallbackReleasesUrl = 'https://github.com/anzutm/anibase-local/releases';

        function setUpdateStatus(state, message) {
            if (!updateStatusPill) return;
            updateStatusPill.classList.remove('is-update', 'is-ok', 'is-idle', 'is-error');
            updateStatusPill.classList.add(state);
            if (updateStatusLabel) {
                updateStatusLabel.textContent = message;
            } else {
                updateStatusPill.textContent = message;
            }
        }

        function setUpdateFeedback(state, message) {
            if (!updateCheckFeedback) return;
            updateCheckFeedback.className = `settings-test-feedback desktop-update-feedback ${state}`;
            updateCheckFeedback.dataset.state = state;
            updateCheckFeedback.setAttribute('role', state === 'error' ? 'alert' : 'status');
            updateCheckFeedback.hidden = false;
            if (updateCheckFeedbackMessage) {
                updateCheckFeedbackMessage.textContent = message;
            } else {
                updateCheckFeedback.textContent = message;
            }
        }

        function sanitizeGithubHttpsUrl(rawUrl) {
            if (typeof rawUrl !== 'string' || !rawUrl.trim()) {
                return fallbackReleasesUrl;
            }
            try {
                const parsed = new URL(rawUrl.trim());
                if (parsed.protocol === 'https:') {
                    return parsed.href;
                }
            } catch (_err) {
                return fallbackReleasesUrl;
            }
            return fallbackReleasesUrl;
        }

        function formatUpdateTimestamp(epochSec) {
            const numeric = Number(epochSec) || 0;
            if (numeric <= 0) {
                return 'Never checked';
            }
            try {
                return new Intl.DateTimeFormat('en-US', {
                    dateStyle: 'medium',
                    timeStyle: 'short',
                }).format(new Date(numeric * 1000));
            } catch (_err) {
                return new Date(numeric * 1000).toLocaleString();
            }
        }

        function applyUpdateUi(data, { showFeedback = false } = {}) {
            if (!data || typeof data !== 'object') return;
            const safeUrl = sanitizeGithubHttpsUrl(data.release_url);
            if (updateCurrentVersion && data.current_version) {
                updateCurrentVersion.textContent = `v${data.current_version}`;
            }
            if (updateLatestVersion) {
                if (data.has_checked || data.update_available || (data.ok && data.latest_version)) {
                    updateLatestVersion.textContent = `v${data.latest_version || data.current_version || ''}`;
                }
            }
            if (updateLastChecked && typeof data.last_checked_at !== 'undefined') {
                updateLastChecked.dataset.lastChecked = String(data.last_checked_at || 0);
                updateLastChecked.textContent = formatUpdateTimestamp(data.last_checked_at);
            }
            if (btnViewReleases) btnViewReleases.href = safeUrl;
            if (updateDownloadLink) updateDownloadLink.href = safeUrl;

            const hasUpdate = Boolean(data.update_available);
            if (navUpdateBadge) {
                navUpdateBadge.hidden = !hasUpdate;
            }
            if (updateStatusPill) {
                if (!data.ok && showFeedback) {
                    setUpdateStatus('is-error', 'Check failed');
                } else if (hasUpdate) {
                    setUpdateStatus('is-update', 'Update available');
                } else if (data.has_checked || data.ok) {
                    setUpdateStatus('is-ok', 'Up to date');
                } else {
                    setUpdateStatus('is-idle', 'Not checked');
                }
            }

            if (updateReleaseDetails) {
                updateReleaseDetails.hidden = !hasUpdate;
                if (hasUpdate) {
                    if (updateReleaseTitle) {
                        updateReleaseTitle.textContent = data.release_name || `v${data.latest_version}`;
                    }
                    if (updateReleaseDate) {
                        updateReleaseDate.textContent = data.published_at ? String(data.published_at).slice(0, 10) : '';
                    }
                    if (updateReleaseNotes) {
                        const notes = String(data.release_notes || '').trim();
                        updateReleaseNotes.textContent = notes
                            ? (notes.length > 900 ? `${notes.slice(0, 900)}...` : notes)
                            : 'A new release is available to download on GitHub Releases.';
                    }
                    if (btnInstallUpdate) {
                        const canAuto = Boolean(data.can_auto_update && data.download_asset_url);
                        btnInstallUpdate.disabled = !canAuto;
                        btnInstallUpdate.title = canAuto
                            ? `Download & auto-install ${data.download_asset_name || ''}`
                            : (data.auto_update_reason || 'Auto-update is not available in this mode');
                        if (btnInstallUpdateLabel) {
                            const mb = data.download_asset_size ? ` (${Math.round(Number(data.download_asset_size) / 1048576)} MB)` : '';
                            btnInstallUpdateLabel.textContent = `Update Now${mb}`;
                        }
                    }
                    if (updateAutoNote) {
                        const showReason = !Boolean(data.can_auto_update && data.download_asset_url) && Boolean(data.auto_update_reason);
                        updateAutoNote.hidden = !showReason;
                        if (showReason) {
                            updateAutoNote.textContent = data.auto_update_reason;
                        }
                    }
                }
            }

            if (showFeedback && updateCheckFeedback) {
                if (!data.ok) {
                    setUpdateFeedback('error', data.error || 'Failed to reach GitHub Releases.');
                } else if (hasUpdate) {
                    setUpdateFeedback('success', `New release v${data.latest_version} is available on GitHub.`);
                } else {
                    setUpdateFeedback('success', `AniBase is up to date (v${data.current_version}).`);
                }
            }
        }

        if (updateLastChecked) {
            updateLastChecked.textContent = formatUpdateTimestamp(updateLastChecked.dataset.lastChecked);
        }

        if (btnCheckUpdates) {
            const defaultBtnHtml = btnCheckUpdates.innerHTML;
            btnCheckUpdates.addEventListener('click', async () => {
                btnCheckUpdates.disabled = true;
                btnCheckUpdates.textContent = 'Checking GitHub...';
                setUpdateFeedback('loading', 'Checking the latest release on GitHub.');
                try {
                    const token = getSettingsActionToken();
                    const res = await fetch('/api/desktop/check-update?force=1', {
                        method: 'POST',
                        headers: {
                            'X-AniBase-Action-Token': token,
                            'X-Action-Token': token,
                        },
                    });
                    const data = await res.json();
                    applyUpdateUi(data, { showFeedback: true });
                } catch (_err) {
                    setUpdateStatus('is-error', 'Check failed');
                    setUpdateFeedback('error', 'Could not connect to GitHub Releases.');
                } finally {
                    btnCheckUpdates.disabled = false;
                    btnCheckUpdates.innerHTML = defaultBtnHtml;
                }
            });

            const initialCheckedAt = Number(updateLastChecked?.dataset.lastChecked || 0);
            const cacheAgeSec = initialCheckedAt > 0 ? (Date.now() / 1000) - initialCheckedAt : Infinity;
            if (cacheAgeSec >= 14400) {
                fetch('/api/desktop/check-update')
                    .then((res) => (res.ok ? res.json() : null))
                    .then((data) => {
                        if (data && data.ok) {
                            applyUpdateUi(data, { showFeedback: false });
                        }
                    })
                    .catch(() => {});
            }
        }

        function formatBytesMb(bytes) {
            const val = Number(bytes) || 0;
            if (val <= 0) return '0 MB';
            return `${(val / 1048576).toFixed(1)} MB`;
        }

        let updatePollTimer = null;
        function waitForRestartAndReload() {
            let attempts = 0;
            const reconnectTimer = setInterval(async () => {
                attempts += 1;
                if (attempts > 45) {
                    clearInterval(reconnectTimer);
                    return;
                }
                try {
                    const probe = await fetch('/api/desktop/status', { cache: 'no-store' });
                    if (probe.ok) {
                        clearInterval(reconnectTimer);
                        window.location.reload();
                    }
                } catch (_err) {
                    // Server is still restarting; keep waiting
                }
            }, 1500);
        }

        function renderAutoUpdateProgress(st) {
            if (!st || !updateInstallProgress) return;
            updateInstallProgress.hidden = false;
            const pct = Math.max(0, Math.min(100, Number(st.progress_percent) || 0));
            if (updateProgressLabel) {
                updateProgressLabel.textContent = st.message || 'Processing update...';
            }
            if (updateProgressPercent) {
                updateProgressPercent.textContent = st.state === 'restarting' ? '100%' : `${Math.round(pct)}%`;
            }
            if (updateProgressFill) {
                updateProgressFill.style.width = `${st.state === 'restarting' ? 100 : pct}%`;
            }
            if (updateProgressDetail) {
                if (st.state === 'downloading' && st.total_bytes > 0) {
                    updateProgressDetail.textContent = `${st.asset_name || ''} — ${formatBytesMb(st.downloaded_bytes)} / ${formatBytesMb(st.total_bytes)}`;
                } else if (st.state === 'restarting') {
                    updateProgressDetail.textContent = 'Closing AniBase, updating app folder, and restarting automatically...';
                } else if (st.state === 'error') {
                    updateProgressDetail.textContent = st.error || 'An error occurred during the update.';
                } else {
                    updateProgressDetail.textContent = st.asset_name || '';
                }
            }
        }

        function pollAutoUpdateProgress() {
            if (updatePollTimer) clearInterval(updatePollTimer);
            updatePollTimer = setInterval(async () => {
                try {
                    const res = await fetch('/api/desktop/update/status', { cache: 'no-store' });
                    if (!res.ok) return;
                    const st = await res.json();
                    renderAutoUpdateProgress(st);
                    if (st.state === 'restarting') {
                        clearInterval(updatePollTimer);
                        updatePollTimer = null;
                        if (updateCheckFeedback) {
                            setUpdateFeedback('success', st.message || 'Update ready. Restarting AniBase.');
                        }
                        setTimeout(waitForRestartAndReload, 2500);
                    } else if (st.state === 'error') {
                        clearInterval(updatePollTimer);
                        updatePollTimer = null;
                        if (btnInstallUpdate) btnInstallUpdate.disabled = false;
                        if (btnCheckUpdates) btnCheckUpdates.disabled = false;
                        if (updateCheckFeedback) {
                            setUpdateFeedback('error', st.error || 'Failed to update application.');
                        }
                    }
                } catch (_err) {
                    clearInterval(updatePollTimer);
                    updatePollTimer = null;
                    waitForRestartAndReload();
                }
            }, 450);
        }

        if (btnInstallUpdate) {
            btnInstallUpdate.addEventListener('click', async () => {
                if (btnInstallUpdate.disabled) return;
                btnInstallUpdate.disabled = true;
                if (btnCheckUpdates) btnCheckUpdates.disabled = true;
                renderAutoUpdateProgress({
                    state: 'downloading',
                    progress_percent: 0,
                    message: 'Starting update download...',
                });
                try {
                    const token = getSettingsActionToken();
                    const res = await fetch('/api/desktop/update/install', {
                        method: 'POST',
                        headers: {
                            'X-AniBase-Action-Token': token,
                            'X-Action-Token': token,
                        },
                    });
                    const data = await res.json();
                    if (!res.ok || !data.ok) {
                        throw new Error(data.message || data.error || 'Failed to start auto-update.');
                    }
                    renderAutoUpdateProgress(data);
                    pollAutoUpdateProgress();
                } catch (err) {
                    btnInstallUpdate.disabled = false;
                    if (btnCheckUpdates) btnCheckUpdates.disabled = false;
                    renderAutoUpdateProgress({
                        state: 'error',
                        progress_percent: 0,
                        message: 'Update failed',
                        error: err.message || 'Failed to start auto-update.',
                    });
                    if (updateCheckFeedback) {
                        setUpdateFeedback('error', err.message || 'Failed to start auto-update.');
                    }
                }
            });

            fetch('/api/desktop/update/status', { cache: 'no-store' })
                .then((res) => (res.ok ? res.json() : null))
                .then((st) => {
                    if (!st || !st.ok) return;
                    const activeStates = new Set(['downloading', 'extracting', 'verifying', 'applying', 'restarting']);
                    if (activeStates.has(st.state)) {
                        if (updateReleaseDetails) updateReleaseDetails.hidden = false;
                        btnInstallUpdate.disabled = true;
                        if (btnCheckUpdates) btnCheckUpdates.disabled = true;
                        renderAutoUpdateProgress(st);
                        if (st.state === 'restarting') {
                            waitForRestartAndReload();
                        } else {
                            pollAutoUpdateProgress();
                        }
                    }
                })
                .catch(() => {});
        }
    })();

    // =========================================================================
    // 6. Keyboard Shortcuts Manager (Search, Category Filter, Conflict, Record)
    // =========================================================================
    (function initShortcutsManager() {
        let activeRecorderBtn = null;
        let recordingActionId = null;

        const shortcutItems = document.querySelectorAll('.shortcut-item');
        const resetAllBtn = document.getElementById('resetAllShortcutsBtn');
        const searchInput = document.getElementById('shortcutSearchInput');
        const searchClearBtn = document.getElementById('shortcutSearchClearBtn');
        const categoryPills = document.getElementById('shortcutCategoryPills');
        const filterCountEl = document.getElementById('shortcutFilterCount');
        const shortcutsContainer = document.getElementById('shortcutsContainer');
        let activeCategory = 'all';

        document.querySelectorAll('.shortcuts-group').forEach((group) => {
            const title = group.querySelector('.shortcuts-group-title');
            if (!title) return;
            const count = group.querySelectorAll('.shortcut-item').length;
            title.textContent = `${title.textContent.trim()} · ${count}`;
        });

        function checkShortcutDuplicates() {
            const keyMap = {};
            const actionLabels = {};

            shortcutItems.forEach((item) => {
                const input = item.querySelector('input[type="hidden"]');
                const resetBtn = item.querySelector('.shortcut-reset-btn');
                const isModified = Boolean(input && input.value.trim() !== item.dataset.defaultKey);
                item.classList.toggle('is-modified', isModified);
                if (resetBtn) resetBtn.disabled = !isModified;

                const key = input ? input.value.trim().toLowerCase() : '';
                const actionId = item.dataset.actionId;
                const label = item.dataset.label || item.querySelector('.shortcut-name')?.textContent || actionId;
                actionLabels[actionId] = label;

                if (!key) return;
                if (!keyMap[key]) keyMap[key] = [];
                keyMap[key].push({ item, actionId, label, rawKey: input.value.trim() });
            });

            const conflictPairs = [];

            shortcutItems.forEach((item) => {
                const btn = item.querySelector('.shortcut-key-btn');
                const input = item.querySelector('input[type="hidden"]');
                const key = input ? input.value.trim().toLowerCase() : '';
                const actionId = item.dataset.actionId;
                const notice = item.querySelector('.shortcut-conflict-notice');
                const matches = (keyMap[key] || []).filter((entry) => entry.actionId !== actionId);

                if (matches.length > 0) {
                    btn.classList.add('has-conflict');
                    const conflictingNames = matches.map((m) => `"${m.label}"`).join(', ');
                    btn.setAttribute('title', `Key conflict: also used by ${conflictingNames}`);

                    if (notice) {
                        notice.innerHTML = `<span class="conflict-tag">${SVG_ICONS.warn} Conflicts with: <strong>${escapeHtml(matches.map((m) => m.label).join(', '))}</strong></span>`;
                        notice.hidden = false;
                    }

                    const pairKey = [actionId, matches[0].actionId].sort().join(':');
                    if (!conflictPairs.some((p) => p.pairKey === pairKey)) {
                        conflictPairs.push({
                            pairKey,
                            key: matches[0].rawKey || key,
                            action1: actionLabels[actionId],
                            action2: matches.map((m) => m.label).join(', '),
                        });
                    }
                } else {
                    btn.classList.remove('has-conflict');
                    btn.setAttribute('title', 'Click to change. Esc cancels recording.');
                    if (notice) {
                        notice.innerHTML = '';
                        notice.hidden = true;
                    }
                }
            });

            const banner = document.getElementById('shortcutsConflictBanner');
            const bannerText = document.getElementById('shortcutsConflictBannerText');
            if (banner && bannerText) {
                if (conflictPairs.length > 0) {
                    const listHtml = conflictPairs.map((p) =>
                        `<strong>"${escapeHtml(p.action1)}"</strong> &amp; <strong>"${escapeHtml(p.action2)}"</strong> both use <kbd>${escapeHtml(p.key)}</kbd>`
                    ).join(' &middot; ');
                    bannerText.innerHTML = `<span><strong>Shortcut Conflict (${conflictPairs.length}):</strong> ${listHtml}</span>`;
                    banner.hidden = false;
                } else {
                    banner.hidden = true;
                    bannerText.innerHTML = '';
                }
            }
        }

        function applyShortcutFilter() {
            const query = searchInput ? searchInput.value.trim().toLowerCase() : '';
            if (searchClearBtn) {
                searchClearBtn.hidden = !query;
            }

            let visibleCount = 0;
            const groups = document.querySelectorAll('.shortcuts-group');

            groups.forEach((group) => {
                const groupCat = group.dataset.category || '';
                const items = group.querySelectorAll('.shortcut-item');
                let groupHasVisible = false;

                items.forEach((item) => {
                    const label = (item.dataset.label || '').toLowerCase();
                    const desc = (item.querySelector('.shortcut-desc')?.textContent || '').toLowerCase();
                    const keyInput = item.querySelector('input[type="hidden"]');
                    const keyVal = (keyInput ? keyInput.value : '').toLowerCase();
                    const itemCat = item.dataset.category || groupCat;

                    const matchesCat = (activeCategory === 'all' || itemCat === activeCategory);
                    const matchesQuery = !query || label.includes(query) || desc.includes(query) || keyVal.includes(query);

                    if (matchesCat && matchesQuery) {
                        item.hidden = false;
                        groupHasVisible = true;
                        visibleCount += 1;
                    } else {
                        item.hidden = true;
                    }
                });

                group.hidden = !groupHasVisible;
            });

            if (filterCountEl) {
                if (query || activeCategory !== 'all') {
                    filterCountEl.textContent = `Showing ${visibleCount} of ${shortcutItems.length} shortcuts`;
                } else {
                    filterCountEl.textContent = `${shortcutItems.length} shortcuts`;
                }
            }

            let emptyState = document.getElementById('shortcutsEmptyState');
            if (visibleCount === 0) {
                if (!emptyState && shortcutsContainer) {
                    emptyState = document.createElement('div');
                    emptyState.id = 'shortcutsEmptyState';
                    emptyState.className = 'shortcuts-empty-state';
                    shortcutsContainer.appendChild(emptyState);
                }
                if (emptyState) {
                    emptyState.innerHTML = `
                        <p>No shortcuts match "${escapeHtml(query)}".</p>
                        <button type="button" class="shortcuts-reset-filter-btn" id="resetShortcutFilterBtn">Reset Filter</button>
                    `;
                    emptyState.hidden = false;
                    document.getElementById('resetShortcutFilterBtn')?.addEventListener('click', () => {
                        if (searchInput) searchInput.value = '';
                        activeCategory = 'all';
                        categoryPills?.querySelectorAll('.shortcuts-cat-pill').forEach((p) => p.classList.toggle('active', p.dataset.category === 'all'));
                        applyShortcutFilter();
                    });
                }
            } else if (emptyState) {
                emptyState.hidden = true;
            }
        }

        if (searchInput) searchInput.addEventListener('input', applyShortcutFilter);
        if (searchClearBtn) {
            searchClearBtn.addEventListener('click', () => {
                if (searchInput) searchInput.value = '';
                applyShortcutFilter();
                searchInput?.focus();
            });
        }

        if (categoryPills) {
            categoryPills.addEventListener('click', (e) => {
                const pill = e.target.closest('.shortcuts-cat-pill');
                if (!pill) return;
                categoryPills.querySelectorAll('.shortcuts-cat-pill').forEach((p) => p.classList.remove('active'));
                pill.classList.add('active');
                activeCategory = pill.dataset.category;
                applyShortcutFilter();
            });
        }

        function stopRecording(restorePrevious = true) {
            if (!activeRecorderBtn) return;
            const prevHtml = activeRecorderBtn.dataset.prevHtml;
            if (prevHtml !== undefined) {
                const display = activeRecorderBtn.querySelector('.shortcut-key-display');
                if (restorePrevious && display && activeRecorderBtn.classList.contains('is-recording')) {
                    display.innerHTML = prevHtml;
                }
                delete activeRecorderBtn.dataset.prevHtml;
            }
            activeRecorderBtn.classList.remove('is-recording');
            window.removeEventListener('keydown', handleRecordKeyDown, true);
            window.removeEventListener('click', handleOutsideClick, true);
            activeRecorderBtn = null;
            recordingActionId = null;
        }

        function handleOutsideClick(e) {
            if (activeRecorderBtn && !activeRecorderBtn.contains(e.target)) {
                stopRecording();
            }
        }

        function formatRecordedCombo(e) {
            const parts = [];
            if (e.ctrlKey) parts.push('Ctrl');
            if (e.altKey) parts.push('Alt');
            if (e.shiftKey) parts.push('Shift');
            if (e.metaKey) parts.push('Meta');

            let key = e.key;
            if (e.code === 'Space' || key === ' ') {
                key = 'Space';
            } else if (key === '+' || e.code === 'NumpadAdd' || (key === '=' && e.shiftKey)) {
                key = '+';
            } else if (key === '-' || e.code === 'NumpadSubtract') {
                key = '-';
            } else if (key === '?') {
                key = '?';
            } else if (key.startsWith('Arrow')) {
                // Keep ArrowLeft, ArrowRight, ArrowUp, ArrowDown
            } else if (key.length === 1) {
                key = parts.length > 0 ? key.toUpperCase() : key.toLowerCase();
            }

            if (['Control', 'Shift', 'Alt', 'Meta'].includes(key)) {
                return null;
            }

            parts.push(key);
            return parts.join('+');
        }

        function renderSettingsKeycaps(el, rawKey) {
            if (!el) return;
            const ks = String(rawKey || '').trim();
            const kmap = {
                arrowleft: '←', arrowright: '→', arrowup: '↑', arrowdown: '↓',
                escape: 'Esc', enter: '↵', space: 'Space',
                ctrl: 'Ctrl', control: 'Ctrl', shift: 'Shift', alt: 'Alt', meta: 'Cmd',
            };
            const kparts = ks === '+' ? ['+'] : (ks.endsWith('++') ? ks.slice(0, -2).split('+').concat(['+']) : ks.split('+'));
            el.innerHTML = kparts
                .map((p) => p.trim())
                .filter(Boolean)
                .map((p) => {
                    const lo = p.toLowerCase();
                    const label = kmap[lo] || (p.length === 1 ? p.toUpperCase() : p);
                    const isSymbol = ['-', '+', '?', 'arrowleft', 'arrowright', 'arrowup', 'arrowdown'].includes(lo);
                    return `<kbd${isSymbol ? ' class="shortcut-key-symbol"' : ''}>${escapeHtml(label)}</kbd>`;
                })
                .join('<span class="shortcut-key-separator" aria-hidden="true">+</span>');
        }

        function handleRecordKeyDown(e) {
            if (!activeRecorderBtn) return;
            e.preventDefault();
            e.stopPropagation();

            if (e.key === 'Escape') {
                stopRecording();
                return;
            }

            const combo = formatRecordedCombo(e);
            if (!combo) return;

            const input = document.getElementById(`shortcut_input_${recordingActionId}`);
            const display = activeRecorderBtn.querySelector('.shortcut-key-display');

            if (input && display) {
                input.value = combo;
                renderSettingsKeycaps(display, combo);
            }

            stopRecording(false);
            checkShortcutDuplicates();
            applyShortcutFilter();
        }

        function startRecording(btn, actionId) {
            if (activeRecorderBtn) stopRecording();
            activeRecorderBtn = btn;
            recordingActionId = actionId;
            const display = btn.querySelector('.shortcut-key-display');
            if (display) {
                btn.dataset.prevHtml = display.innerHTML;
                display.innerHTML = '<span class="shortcut-recording-hint">Press key · Esc</span>';
            }
            btn.classList.add('is-recording');

            setTimeout(() => {
                window.addEventListener('keydown', handleRecordKeyDown, true);
                window.addEventListener('click', handleOutsideClick, true);
            }, 10);
        }

        shortcutItems.forEach((item) => {
            const actionId = item.dataset.actionId;
            const defaultKey = item.dataset.defaultKey;
            const btn = item.querySelector('.shortcut-key-btn');
            const resetBtn = item.querySelector('.shortcut-reset-btn');
            const input = item.querySelector('input[type="hidden"]');
            const display = item.querySelector('.shortcut-key-display');
            let recordingWasActiveOnPointerDown = false;

            item.addEventListener('pointerdown', () => {
                recordingWasActiveOnPointerDown = Boolean(activeRecorderBtn && item.contains(activeRecorderBtn));
            });
            item.addEventListener('pointerup', () => {
                window.setTimeout(() => {
                    recordingWasActiveOnPointerDown = false;
                }, 0);
            });
            item.addEventListener('pointercancel', () => {
                recordingWasActiveOnPointerDown = false;
            });
            item.addEventListener('click', (e) => {
                const wasRecording = recordingWasActiveOnPointerDown;
                recordingWasActiveOnPointerDown = false;
                if (wasRecording || e.target.closest('.shortcut-key-btn, .shortcut-reset-btn')) return;
                btn?.click();
            });
            item.addEventListener('keydown', (e) => {
                if (e.target !== item || !['Enter', ' '].includes(e.key)) return;
                e.preventDefault();
                btn?.click();
            });

            if (btn) {
                btn.addEventListener('click', (e) => {
                    e.stopPropagation();
                    if (btn.classList.contains('is-recording')) {
                        stopRecording();
                    } else {
                        startRecording(btn, actionId);
                    }
                });
            }

            if (resetBtn) {
                resetBtn.addEventListener('click', (e) => {
                    e.stopPropagation();
                    if (input && display) {
                        input.value = defaultKey;
                        renderSettingsKeycaps(display, defaultKey);
                    }
                    checkShortcutDuplicates();
                    applyShortcutFilter();
                });
            }
        });

        if (resetAllBtn) {
            resetAllBtn.addEventListener('click', () => {
                shortcutItems.forEach((item) => {
                    const defaultKey = item.dataset.defaultKey;
                    const input = item.querySelector('input[type="hidden"]');
                    const display = item.querySelector('.shortcut-key-display');
                    if (input && display && defaultKey) {
                        input.value = defaultKey;
                        renderSettingsKeycaps(display, defaultKey);
                    }
                });
                checkShortcutDuplicates();
                applyShortcutFilter();
            });
        }

        checkShortcutDuplicates();
        applyShortcutFilter();
    })();

    // =========================================================================
    // 7. Maintenance Interactive AJAX & Cache Sizes
    // =========================================================================
    (function initMaintenanceModule() {
        const btnRefresh = document.getElementById('btnRefreshCacheSize');
        const maintenanceButtons = document.querySelectorAll('.maintenance-btn[data-maintenance-target]');
        const feedbackEl = document.getElementById('maintenanceFeedback');
        const confirmDialog = document.getElementById('maintenanceConfirmDialog');
        const confirmMessage = document.getElementById('maintenanceConfirmMessage');
        const confirmButton = confirmDialog?.querySelector('[data-maintenance-confirm]');
        const confirmButtonLabel = confirmDialog?.querySelector('[data-maintenance-confirm-label]');
        const cancelButton = confirmDialog?.querySelector('[data-maintenance-cancel]');
        const actionToken = getSettingsActionToken();
        let pendingMaintenanceAction = null;

        const sizeEls = {
            posters: document.getElementById('cacheSizePosters'),
            thumbnails: document.getElementById('cacheSizeThumbnails'),
            subtitles: document.getElementById('cacheSizeSubtitles'),
            metadata: document.getElementById('cacheSizeMetadata'),
            database: document.getElementById('cacheSizeDatabase'),
            total: document.getElementById('cacheSizeTotal'),
        };

        function updateCacheSizeDisplays(sizes) {
            if (!sizes) return;
            if (sizes.posters && sizeEls.posters) sizeEls.posters.textContent = sizes.posters.formatted;
            if (sizes.thumbnails && sizeEls.thumbnails) sizeEls.thumbnails.textContent = sizes.thumbnails.formatted;
            if (sizes.subtitles && sizeEls.subtitles) sizeEls.subtitles.textContent = sizes.subtitles.formatted;
            if (sizes.metadata && sizeEls.metadata) sizeEls.metadata.textContent = sizes.metadata.formatted;
            if (sizes.database && sizeEls.database) sizeEls.database.textContent = sizes.database.formatted;
            if (sizes.total && sizeEls.total) sizeEls.total.textContent = sizes.total.formatted;
        }

        async function fetchCacheSizes() {
            if (btnRefresh) btnRefresh.classList.add('is-refreshing');
            try {
                const res = await fetch('/api/settings/cache-size');
                const data = await res.json();
                if (data && data.ok && data.sizes) {
                    updateCacheSizeDisplays(data.sizes);
                }
            } catch (err) {
                console.warn('Failed to refresh cache sizes:', err);
            } finally {
                if (btnRefresh) {
                    setTimeout(() => btnRefresh.classList.remove('is-refreshing'), 450);
                }
            }
        }

        if (btnRefresh) {
            btnRefresh.addEventListener('click', (e) => {
                e.preventDefault();
                fetchCacheSizes();
            });
        }

        function showFeedback(message, type = 'success') {
            if (!feedbackEl) return;
            feedbackEl.className = 'maintenance-inline-feedback maintenance-inline-feedback--' + type;
            feedbackEl.setAttribute('role', type === 'error' ? 'alert' : 'status');
            const messageEl = feedbackEl.querySelector('[data-maintenance-feedback-message]');
            if (messageEl) {
                messageEl.textContent = message;
            } else {
                feedbackEl.textContent = message;
            }
            feedbackEl.hidden = false;
            feedbackEl.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }

        async function runMaintenanceAction(btn, target) {
            const originalText = btn.innerHTML;
            maintenanceButtons.forEach((button) => { button.disabled = true; });
            btn.setAttribute('aria-busy', 'true');
            btn.innerHTML = '<span class="maintenance-spinner"></span> Processing...';
            if (feedbackEl) feedbackEl.hidden = true;

            try {
                const response = await fetch('/settings/cleanup-cache', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-Requested-With': 'XMLHttpRequest',
                        'Accept': 'application/json',
                        'X-AniBase-Action-Token': actionToken,
                        'X-Action-Token': actionToken,
                    },
                    body: JSON.stringify({
                        action_token: actionToken,
                        target,
                    }),
                });

                const result = await response.json();
                if (response.ok && result.ok) {
                    showFeedback(result.message || 'Cache cleaned successfully.', 'success');
                    if (result.sizes) {
                        updateCacheSizeDisplays(result.sizes);
                    } else {
                        fetchCacheSizes();
                    }
                } else {
                    showFeedback(result.error || 'Operation failed.', 'error');
                }
            } catch (err) {
                console.error('Maintenance request failed:', err);
                showFeedback('Could not confirm the maintenance result. Check the current state before retrying.', 'error');
            } finally {
                maintenanceButtons.forEach((button) => { button.disabled = false; });
                btn.removeAttribute('aria-busy');
                btn.innerHTML = originalText;
                btn.focus({ preventScroll: true });
            }
        }

        const confirmationCopy = {
            subtitles: {
                message: 'Extracted subtitles and font files will be removed. AniBase re-extracts them during playback.',
                action: 'Clean subtitles',
            },
            thumbnails: {
                message: 'Cached episode thumbnails and seek previews will be removed.',
                action: 'Clean thumbnails',
            },
        };

        maintenanceButtons.forEach((btn) => {
            btn.addEventListener('click', (event) => {
                event.preventDefault();
                const target = btn.dataset.maintenanceTarget || 'orphan';
                const confirmation = confirmationCopy[target];
                if (!confirmation) {
                    runMaintenanceAction(btn, target);
                    return;
                }

                if (!confirmDialog || typeof confirmDialog.showModal !== 'function') {
                    window.AniBaseUI?.confirm(confirmation.message, {
                        title: confirmation.title || 'Confirm Maintenance',
                        confirmText: confirmation.confirmText || 'Continue',
                        danger: true,
                    }).then((ok) => {
                        if (ok) runMaintenanceAction(btn, target);
                    });
                    return;
                }

                pendingMaintenanceAction = { button: btn, target };
                if (confirmMessage) confirmMessage.textContent = confirmation.message;
                if (confirmButtonLabel) confirmButtonLabel.textContent = confirmation.action;
                confirmDialog.showModal();
                cancelButton?.focus();
            });
        });

        if (confirmDialog) {
            confirmDialog.addEventListener('keydown', (event) => {
                if (event.key === 'Escape') {
                    event.preventDefault();
                    event.stopPropagation();
                    confirmDialog.close();
                }
            }, true);

            confirmDialog.addEventListener('close', () => {
                const pending = pendingMaintenanceAction;
                pendingMaintenanceAction = null;
                if (pending?.button && !pending.button.disabled) {
                    pending.button.focus({ preventScroll: true });
                }
            });
        }

        confirmButton?.addEventListener('click', () => {
            const pending = pendingMaintenanceAction;
            pendingMaintenanceAction = null;
            confirmDialog?.close();
            if (pending) runMaintenanceAction(pending.button, pending.target);
        });

        cancelButton?.addEventListener('click', () => confirmDialog?.close());
    })();

    // =========================================================================
    // 8. Sidebar Navigation, Quick Filter & Health Strip Scroll Jump
    // =========================================================================
    (function initSettingsWorkspaceNav() {
        const navLinks = Array.from(document.querySelectorAll('.settings-nav a[href^="#settings-"]'));
        const cards = Array.from(document.querySelectorAll('.settings-page .settings-card[id^="settings-"]'));
        const filterInput = document.getElementById('settingsQuickFilter');
        const filterEmpty = document.getElementById('settingsFilterEmpty');
        const statusTriggers = Array.from(document.querySelectorAll('.settings-status-card[data-scroll-target], .settings-status-card[href^="#"], .settings-health-item[data-scroll-target]'));
        if (!navLinks.length || !cards.length) return;

        // All sections are always listed; the sidebar follows scroll position.
        let activeId = cards[0].id;

        function resolveCardId(rawTarget) {
            const clean = String(rawTarget || '').replace(/^#/, '');
            if (!clean) return cards[0].id;
            const direct = document.getElementById(clean);
            if (direct && direct.classList.contains('settings-card')) return direct.id;
            const parentCard = direct ? direct.closest('.settings-card[id^="settings-"]') : null;
            return parentCard ? parentCard.id : cards[0].id;
        }

        function updateNavHighlight(id) {
            navLinks.forEach((link) => {
                const isActive = link.getAttribute('href').slice(1) === id;
                link.classList.toggle('is-active', isActive);
                if (isActive) {
                    link.setAttribute('aria-current', 'location');
                } else {
                    link.removeAttribute('aria-current');
                }
            });
        }

        function applyVisibility() {
            const query = (filterInput ? filterInput.value : '').trim().toLowerCase();
            cards.forEach((card) => {
                const matches = !query || (card.textContent || '').toLowerCase().includes(query);
                card.classList.toggle('is-tab-hidden', !matches);
            });
            updateNavHighlight(query ? '' : activeId);
            if (filterEmpty) {
                const hasVisibleCards = cards.some((card) => !card.classList.contains('is-tab-hidden'));
                filterEmpty.hidden = !query || hasVisibleCards;
            }
        }

        function scrollToTarget(rawTarget) {
            const clean = String(rawTarget || '').replace(/^#/, '');
            const targetEl = document.getElementById(clean) || document.getElementById(activeId);
            if (!targetEl) return;
            const behavior = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth';
            targetEl.scrollIntoView({ behavior, block: 'start' });
            if (targetEl.tagName === 'INPUT' || targetEl.tagName === 'SELECT') {
                setTimeout(() => targetEl.focus(), 320);
            }
            const highlightCard = targetEl.closest('.settings-card') || targetEl;
            highlightCard.classList.remove('settings-card-highlight');
            void highlightCard.offsetWidth;
            highlightCard.classList.add('settings-card-highlight');
            setTimeout(() => highlightCard.classList.remove('settings-card-highlight'), 2200);
        }

        function selectTab(rawTarget, shouldScroll = false) {
            activeId = resolveCardId(rawTarget);
            if (filterInput && filterInput.value) filterInput.value = '';
            applyVisibility();
            if (shouldScroll) {
                scrollToTarget(rawTarget);
            }
        }

        navLinks.forEach((link) => {
            link.addEventListener('click', (e) => {
                e.preventDefault();
                const href = link.getAttribute('href');
                selectTab(href, true);
                history.replaceState(null, '', href);
            });
        });

        statusTriggers.forEach((trigger) => {
            trigger.addEventListener('click', (e) => {
                const rawTarget = trigger.dataset.scrollTarget || trigger.getAttribute('href');
                if (!rawTarget) return;
                e.preventDefault();
                selectTab(rawTarget, true);
                history.replaceState(null, '', `#${activeId}`);
            });
        });

        function syncScrollSpy() {
            if (filterInput && filterInput.value.trim()) return;
            const visibleCards = cards.filter((c) => !c.classList.contains('is-tab-hidden'));
            if (!visibleCards.length) return;
            if (window.scrollY < 48) {
                activeId = visibleCards[0].id;
                updateNavHighlight(activeId);
                return;
            }
            const anchorY = 160;
            let best = visibleCards[0];
            for (const card of visibleCards) {
                if (card.getBoundingClientRect().top <= anchorY) {
                    best = card;
                } else {
                    break;
                }
            }
            if (best.id !== activeId) {
                activeId = best.id;
                updateNavHighlight(activeId);
            }
        }

        if (filterInput) {
            filterInput.addEventListener('input', applyVisibility);
        }

        let scrollSpyRaf = 0;
        window.addEventListener('scroll', () => {
            if (scrollSpyRaf) return;
            scrollSpyRaf = requestAnimationFrame(() => {
                scrollSpyRaf = 0;
                syncScrollSpy();
            });
        }, { passive: true });

        const initialHash = window.location.hash;
        if (initialHash && initialHash.startsWith('#settings-')) {
            activeId = resolveCardId(initialHash);
        }
        applyVisibility();
    })();
});
