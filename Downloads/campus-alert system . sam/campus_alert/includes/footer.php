<?php if (($showNav ?? true)): ?></main><?php endif; ?>
<footer class="bg-dark text-light text-center py-3 mt-5">
  <div class="container">
    <small>&copy; <?= date('Y') ?> Campus Emergency Alert System — Built for campus safety.</small>
  </div>
</footer>
<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
<?php if ($loggedIn ?? false): ?>
<script>
(function () {
  const badge = document.getElementById('unreadBadge');
  if (!badge) return;

  function refreshUnread() {
    fetch('<?= BASE_URL ?>/api/alerts_feed.php', { credentials: 'same-origin' })
      .then(r => r.json())
      .then(data => {
        const unread = data.unread_count || 0;
        if (unread > 0) {
          badge.textContent = unread;
          badge.classList.remove('d-none');
        } else {
          badge.classList.add('d-none');
        }
      })
      .catch(() => { /* fail silently — nav badge is a convenience, not critical */ });
  }

  refreshUnread();
  setInterval(refreshUnread, 15000); // poll every 15s for near real-time updates
})();
</script>
<?php endif; ?>
</body>
</html>
