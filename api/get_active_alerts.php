<?php
require_once __DIR__ . '/../includes/db.php';
require_once __DIR__ . '/../includes/alerts.php';
header('Content-Type: application/json');
header('Cache-Control: no-cache');
try {
    $alerts = getActiveAlerts();
    $out = array_map(fn($a) => [
        'alert_id'   => $a['alert_id'],
        'title'      => $a['title'],
        'message'    => $a['message'],
        'severity'   => $a['severity'],
        'created_at' => $a['created_at'],
    ], $alerts);
    echo json_encode(['success' => true, 'alerts' => $out]);
} catch (Exception $e) {
    http_response_code(500);
    echo json_encode(['success' => false, 'alerts' => []]);
}
