/**
 * alert-notify.js — Campus Emergency Alert System
 *
 * Site-wide notification engine. Included on every logged-in page via
 * includes/footer.php. Responsibilities:
 *   1. Poll api/alerts_feed.php periodically.
 *   2. Detect alerts the user hasn't seen yet in THIS browser session.
 *   3. Pop an animated toast + ring the navbar bell + bump the unread badge.
 *   4. Play a short synthesized alert tone (Web Audio API — no audio file
 *      needed, so it works even without internet access to a CDN).
 *
 * Config is passed in via a small inline <script> block (see footer.php)
 * that sets window.CEAS = { baseUrl, pollMs, soundEnabled }.
 */
(function () {
    'use strict';

    var cfg = window.CEAS || {};
    var BASE_URL = cfg.baseUrl || '';
    var POLL_MS = cfg.pollMs || 12000;
    var STORAGE_KEY = 'ceas_seen_alert_ids';
    var SOUND_KEY = 'ceas_sound_enabled';

    var badge = document.getElementById('unreadBadge');
    var bell = document.getElementById('bellIcon');
    var stack = document.getElementById('ceasToastStack');

    if (!stack) return; // toast container missing (shouldn't happen) — bail quietly

    // ---------------- seen-alert tracking (per browser tab session) ----------------
    function getSeen() {
        try {
            var raw = sessionStorage.getItem(STORAGE_KEY);
            return raw ? JSON.parse(raw) : null; // null = first run this session
        } catch (e) { return null; }
    }
    function saveSeen(ids) {
        try { sessionStorage.setItem(STORAGE_KEY, JSON.stringify(ids.slice(-100))); }
        catch (e) { /* storage unavailable — non-critical */ }
    }

    // ---------------- sound (synthesized, toggleable) ----------------
    function soundEnabled() {
        var v = localStorage.getItem(SOUND_KEY);
        return v === null ? true : v === '1';
    }
    function setSoundEnabled(on) {
        try { localStorage.setItem(SOUND_KEY, on ? '1' : '0'); } catch (e) {}
    }

    var audioCtx = null;
    function playTone(severity) {
        if (!soundEnabled()) return;
        try {
            audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
            if (audioCtx.state === 'suspended') audioCtx.resume();

            var urgent = (severity === 'critical' || severity === 'high');
            var beepCount = severity === 'critical' ? 3 : (severity === 'high' ? 2 : 1);
            var freqA = urgent ? 880 : 587;
            var freqB = urgent ? 660 : 587;
            var now = audioCtx.currentTime;

            for (var i = 0; i < beepCount; i++) {
                var t0 = now + i * 0.3;
                var osc = audioCtx.createOscillator();
                var gain = audioCtx.createGain();
                osc.type = 'sine';
                // two-tone "siren" blip for urgent alerts, single soft chime otherwise
                osc.frequency.setValueAtTime(freqA, t0);
                if (urgent) osc.frequency.setValueAtTime(freqB, t0 + 0.12);

                gain.gain.setValueAtTime(0, t0);
                gain.gain.linearRampToValueAtTime(0.16, t0 + 0.02);
                gain.gain.linearRampToValueAtTime(0, t0 + 0.26);

                osc.connect(gain).connect(audioCtx.destination);
                osc.start(t0);
                osc.stop(t0 + 0.28);
            }
        } catch (e) { /* Web Audio unavailable — fail silently */ }
    }

    // ---------------- bell + badge feedback ----------------
    function ringBell() {
        if (!bell) return;
        bell.classList.remove('ringing');
        void bell.offsetWidth; // restart animation
        bell.classList.add('ringing');
    }
    function bumpBadge(count) {
        if (!badge) return;
        if (count > 0) {
            badge.textContent = count > 99 ? '99+' : String(count);
            badge.classList.remove('d-none');
        } else {
            badge.classList.add('d-none');
        }
        badge.classList.remove('bump');
        void badge.offsetWidth;
        badge.classList.add('bump');
    }

    // ---------------- toast ----------------
    var ICONS = { critical: '🔴', high: '🟠', medium: '🔵', low: '🟢' };
    var LABELS = { critical: 'CRITICAL ALERT', high: 'HIGH ALERT', medium: 'ALERT', low: 'NOTICE' };

    function showToast(alert) {
        var sev = ['critical', 'high', 'medium', 'low'].indexOf(alert.severity) >= 0 ? alert.severity : 'medium';
        var el = document.createElement('div');
        el.className = 'ceas-toast ceas-toast-' + sev;
        el.innerHTML =
            '<div class="ceas-toast-head"><span class="ceas-toast-icon">' + ICONS[sev] + '</span>' + LABELS[sev] + '</div>' +
            '<div class="ceas-toast-title"></div>' +
            '<div class="ceas-toast-msg"></div>';
        el.querySelector('.ceas-toast-title').textContent = alert.title || 'New alert';
        el.querySelector('.ceas-toast-msg').textContent = alert.message || '';

        el.addEventListener('click', function () {
            window.location.href = BASE_URL + '/alerts.php';
        });

        stack.appendChild(el);

        var dismissTimer = setTimeout(function () { dismiss(el); }, 8000);
        el.addEventListener('mouseenter', function () { clearTimeout(dismissTimer); });

        // cap visible toasts at 4 so the stack doesn't take over the screen
        while (stack.children.length > 4) {
            dismiss(stack.children[0]);
        }
    }
    function dismiss(el) {
        if (!el || el.classList.contains('leaving')) return;
        el.classList.add('leaving');
        setTimeout(function () { el.remove(); }, 350);
    }

    // ---------------- poll loop ----------------
    function poll() {
        fetch(BASE_URL + '/api/alerts_feed.php', { credentials: 'same-origin' })
            .then(function (r) { return r.ok ? r.json() : Promise.reject(); })
            .then(function (data) {
                var alerts = data.alerts || [];
                bumpBadge(data.unread_count || 0);

                var seen = getSeen();
                var currentIds = alerts.map(function (a) { return a.alert_id; });

                if (seen === null) {
                    // first poll this tab session — don't spam toasts for alerts
                    // that already existed before the user opened this tab.
                    saveSeen(currentIds);
                    return;
                }

                var fresh = alerts.filter(function (a) {
                    return !a.is_read && seen.indexOf(a.alert_id) === -1;
                });

                if (fresh.length) {
                    // most severe first so the worst alert lands on top of the stack
                    var order = { critical: 0, high: 1, medium: 2, low: 3 };
                    fresh.sort(function (a, b) { return (order[a.severity] ?? 9) - (order[b.severity] ?? 9); });

                    fresh.forEach(showToast);
                    ringBell();
                    playTone(fresh[0].severity);
                }

                saveSeen(currentIds);
            })
            .catch(function () { /* offline or logged out — stay quiet, try again next tick */ });
    }

    // ---------------- sound toggle button (navbar) ----------------
    var soundBtn = document.getElementById('soundToggle');
    function renderSoundBtn() {
        if (!soundBtn) return;
        var on = soundEnabled();
        soundBtn.textContent = on ? '🔊' : '🔇';
        soundBtn.title = on ? 'Alert sound on — click to mute' : 'Alert sound off — click to unmute';
    }
    if (soundBtn) {
        renderSoundBtn();
        soundBtn.addEventListener('click', function () {
            var next = !soundEnabled();
            setSoundEnabled(next);
            renderSoundBtn();
            if (next) playTone('low'); // quick confirmation blip
        });
    }

    poll();
    setInterval(poll, POLL_MS);

    // expose a tiny API in case another page (e.g. dashboard.php) wants to
    // trigger a manual refresh or check the sound preference.
    window.CEASNotify = { poll: poll, playTone: playTone, soundEnabled: soundEnabled, setSoundEnabled: setSoundEnabled };
})();
