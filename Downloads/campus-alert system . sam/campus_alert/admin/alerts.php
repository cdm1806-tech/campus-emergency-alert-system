<?php
require_once __DIR__ . '/../includes/auth.php';
require_once __DIR__ . '/../includes/alerts.php';
requireAdmin();

$formErrors = [];
$formSuccess = null;

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    if (!verifyCSRFToken($_POST['csrf_token'] ?? null)) {
        $formErrors[] = 'Invalid form submission. Please try again.';
    } elseif (($_POST['action'] ?? '') === 'broadcast') {
        $result = broadcastAlert(
            (int) $_SESSION['user_id'],
            $_POST['title'] ?? '',
            $_POST['message'] ?? '',
            $_POST['severity'] ?? 'medium'
        );
        if ($result['success']) {
            $formSuccess = $result['message'];
        } else {
            $formErrors[] = $result['message'];
        }
    } elseif (($_POST['action'] ?? '') === 'deactivate') {
        deactivateAlert((int) ($_POST['alert_id'] ?? 0));
        $formSuccess = 'Alert deactivated.';
    }
}

$db = getDB();
$alerts = $db->query(
    "SELECT a.*, u.name AS creator_name,
            SUM(CASE WHEN n.channel='in_app' THEN 1 ELSE 0 END) AS in_app_count,
            SUM(CASE WHEN n.channel='email' AND n.status='sent' THEN 1 ELSE 0 END) AS email_sent,
            SUM(CASE WHEN n.channel='email' AND n.status='failed' THEN 1 ELSE 0 END) AS email_failed
     FROM alerts a
     JOIN users u ON u.user_id = a.created_by
     LEFT JOIN notifications n ON n.alert_id = a.alert_id
     GROUP BY a.alert_id
     ORDER BY a.created_at DESC"
)->fetchAll();

$pageTitle = 'Broadcast Alerts';
require_once __DIR__ . '/../includes/header.php';
?>

<h3 class="mb-4">Broadcast Emergency Alert</h3>

<?php foreach ($formErrors as $err): ?>
  <div class="alert alert-danger"><?= sanitise($err) ?></div>
<?php endforeach; ?>
<?php if ($formSuccess): ?>
  <div class="alert alert-success"><?= sanitise($formSuccess) ?></div>
<?php endif; ?>

<div class="row g-4">
  <div class="col-md-5">
    <div class="card">
      <div class="card-header bg-danger text-white"><strong>New Alert</strong></div>
      <div class="card-body">
        <form method="POST">
          <input type="hidden" name="csrf_token" value="<?= generateCSRFToken() ?>">
          <input type="hidden" name="action" value="broadcast">

          <div class="mb-3">
            <label class="form-label">Title</label>
            <input type="text" name="title" class="form-control" required maxlength="150" placeholder="e.g. Building C Evacuation">
          </div>

          <div class="mb-3">
            <label class="form-label">Severity</label>
            <select name="severity" class="form-select">
              <option value="low">Low</option>
              <option value="medium" selected>Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </select>
          </div>

          <div class="mb-3">
            <label class="form-label">Message</label>
            <textarea name="message" class="form-control" rows="5" required
                      placeholder="Give clear, actionable instructions..."></textarea>
          </div>

          <button type="submit" class="btn btn-danger w-100" onclick="return confirm('Broadcast this alert to every active user (in-app + email)?');">
            🚨 Broadcast Now
          </button>
        </form>
      </div>
    </div>
  </div>

  <div class="col-md-7">
    <div class="card">
      <div class="card-header bg-white"><strong>Broadcast History</strong></div>
      <div class="card-body table-responsive">
        <table class="table table-sm align-middle">
          <thead>
            <tr>
              <th>Title</th><th>Severity</th><th>Sent by</th>
              <th>In-App</th><th>Email</th><th>Status</th><th></th>
            </tr>
          </thead>
          <tbody>
            <?php foreach ($alerts as $a): ?>
              <tr>
                <td>
                  <?= sanitise($a['title']) ?><br>
                  <span class="text-muted small"><?= sanitise(date('M j, Y g:ia', strtotime($a['created_at']))) ?></span>
                </td>
                <td><span class="badge severity-<?= sanitise($a['severity']) ?>"><?= sanitise(ucfirst($a['severity'])) ?></span></td>
                <td><?= sanitise($a['creator_name']) ?></td>
                <td><?= (int)$a['in_app_count'] ?></td>
                <td>
                  <?= (int)$a['email_sent'] ?> sent
                  <?php if ($a['email_failed'] > 0): ?>
                    <span class="text-danger">/ <?= (int)$a['email_failed'] ?> failed</span>
                  <?php endif; ?>
                </td>
                <td>
                  <?php if ($a['is_active']): ?>
                    <span class="badge bg-success">Active</span>
                  <?php else: ?>
                    <span class="badge bg-secondary">Deactivated</span>
                  <?php endif; ?>
                </td>
                <td>
                  <?php if ($a['is_active']): ?>
                    <form method="POST" onsubmit="return confirm('Deactivate this alert?');">
                      <input type="hidden" name="csrf_token" value="<?= generateCSRFToken() ?>">
                      <input type="hidden" name="action" value="deactivate">
                      <input type="hidden" name="alert_id" value="<?= (int)$a['alert_id'] ?>">
                      <button class="btn btn-sm btn-outline-secondary">Deactivate</button>
                    </form>
                  <?php endif; ?>
                </td>
              </tr>
            <?php endforeach; ?>
            <?php if (empty($alerts)): ?>
              <tr><td colspan="7" class="text-muted text-center">No alerts broadcast yet.</td></tr>
            <?php endif; ?>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</div>

<?php require_once __DIR__ . '/../includes/footer.php'; ?>
