# Runs a list of OBS requests from a JSON file ([{type, data}, ...]) and prints one JSON answer a line.
# Connection and authentication as in the BB2 obs-stream.ps1 (same OBS, same obs-config).
param([string]$Requests)
$ErrorActionPreference = 'Stop'
$root = 'C:\Users\player\.herta-bb2\broadcast'
$utf8 = [Text.Encoding]::UTF8

function Send-Message($operation, $data) {
    $json = @{op=$operation; d=$data} | ConvertTo-Json -Depth 15 -Compress
    $buffer = [ArraySegment[byte]]::new($utf8.GetBytes($json))
    $socket.SendAsync($buffer, [Net.WebSockets.WebSocketMessageType]::Text, $true, $timeout.Token).GetAwaiter().GetResult()
}

function Receive-Message {
    $buffer = [ArraySegment[byte]]::new((New-Object byte[] 65536))
    $stream = [IO.MemoryStream]::new()
    try {
        do {
            $result = $socket.ReceiveAsync($buffer, $timeout.Token).GetAwaiter().GetResult()
            if ($result.MessageType -ne [Net.WebSockets.WebSocketMessageType]::Text) {
                throw 'Expected an OBS text response.'
            }
            $stream.Write($buffer.Array, 0, $result.Count)
        } until ($result.EndOfMessage)
        $utf8.GetString($stream.ToArray()) | ConvertFrom-Json
    } finally { $stream.Dispose() }
}

function Request($type, $data = @{}) {
    $id = [guid]::NewGuid().ToString()
    $null = Send-Message 6 @{requestType=$type; requestId=$id; requestData=$data}
    do { $reply = Receive-Message } until ($reply.op -eq 7 -and $reply.d.requestId -eq $id)
    if (!$reply.d.requestStatus.result) {
        return @{error=$reply.d.requestStatus.code; comment=$reply.d.requestStatus.comment}
    }
    $reply.d.responseData
}

$socket = [Net.WebSockets.ClientWebSocket]::new()
$timeout = [Threading.CancellationTokenSource]::new(115000)
try {
    $socket.ConnectAsync([uri]'ws://127.0.0.1:4455', $timeout.Token).GetAwaiter().GetResult() | Out-Null
    $hello = Receive-Message
    if ($hello.op -ne 0 -or !$hello.d.authentication) { throw 'Expected an authenticated OBS server.' }
    $config = Get-Content -Raw (Join-Path $root 'obs-config\plugin_config\obs-websocket\config.json') | ConvertFrom-Json
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $secret = [Convert]::ToBase64String($sha.ComputeHash($utf8.GetBytes(
            $config.server_password + $hello.d.authentication.salt)))
        $auth = [Convert]::ToBase64String($sha.ComputeHash($utf8.GetBytes(
            $secret + $hello.d.authentication.challenge)))
    } finally { $sha.Dispose() }
    $null = Send-Message 1 @{rpcVersion=1; eventSubscriptions=0; authentication=$auth}
    if ((Receive-Message).op -ne 2) { throw 'OBS authentication failed.' }
    [Console]::OutputEncoding = $utf8
    foreach ($q in ([IO.File]::ReadAllText($Requests, $utf8) | ConvertFrom-Json)) {
        $data = if ($q.data) { $q.data } else { @{} }
        if ($q.type -eq 'Sleep') { Start-Sleep -Milliseconds $q.data.ms; continue }
        $r = Request $q.type $data
        if ($q.save) { [IO.File]::WriteAllBytes($q.save, [Convert]::FromBase64String(($r.imageData -split ',', 2)[1])); $r = @{saved=$q.save} }
        @{type=$q.type; reply=$r} | ConvertTo-Json -Depth 12 -Compress
    }
} finally {
    $timeout.Dispose()
    $socket.Dispose()
}
