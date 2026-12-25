<?php
// Download a YouTube video in PHP 8 with the curl extension:
//   php download.php "https://www.youtube.com/watch?v=jNQXAC9IVRw" 1080 mp4

function call(array $body): array
{
    $request = curl_init('https://suprsonic.ai/v1/video/download');
    curl_setopt_array($request, [
        CURLOPT_POSTFIELDS => json_encode($body),
        CURLOPT_HTTPHEADER => ['Authorization: Bearer ' . getenv('SUPRSONIC_API_KEY'), 'Content-Type: application/json'],
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT => 180,
    ]);
    $answer = json_decode((string) curl_exec($request), true);
    if (!($answer['success'] ?? false)) {
        throw new RuntimeException($answer['error']['message'] ?? (curl_error($request) ?: 'No answer'));
    }
    return $answer['data'];
}

[, $url, $quality, $format] = $argv + [2 => '720', 3 => 'mp4'];
$data = call(['url' => $url, 'quality' => $quality, 'format' => $format]);
while ($data['status'] === 'processing') { // a long video: asking again is free
    sleep((int) ceil($data['retry_after_seconds']));
    $data = call(['job_id' => $data['job_id']]);
}
if (!copy($data['download_url'], $data['filename'])) {
    throw new RuntimeException('The file could not be saved');
}
echo "{$data['filename']}, {$data['quality']}, {$data['duration_seconds']} s\n";
