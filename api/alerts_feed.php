<?php
require_once __DIR__ . '/../includes/auth.php';
require_once __DIR__ . '/../includes/alerts.php';

header('Content-Type: application/json');

if (!isLoggedIn()) {
    http_response_code(401);
    echo json_encode(['error' => 'Not authenticated']);
    exit;
}

$userId = (int) $_SESSION['user_id'];
$alerts = getActiveAlertsForUser($userId);

$unreadCount = 0;
$payload = [];
foreach ($alerts as $a) {
    if (!$a['is_read']) {
        $unreadCount++;
    }
    $payload[] = [
        'alert_id'   => (int) $a['alert_id'],
        'title'      => $a['title'],
        'message'    => $a['message'],
        'severity'   => $a['severity'],
        'created_at' => $a['created_at'],
        'is_read'    => (bool) $a['is_read'],
    ];
}

echo json_encode([
    'alerts'        => $payload,
    'unread_count'  => $unreadCount,
    'server_time'   => date('c'),
]);
