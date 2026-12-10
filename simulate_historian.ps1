# =========================================================
# Configuration
# =========================================================
$DsnName = "AlarmFilterStagingDSN"   # Replace with your Windows System DSN name
$CsvPath = ".\scada_alarm_staging_sample.csv"
$DelayMs = 500                       # 500ms = normal stream, 10ms = burst test
$UseLiveTimestamps = $true

# Open native .NET ODBC connection
$Conn = New-Object System.Data.Odbc.OdbcConnection("DSN=$DsnName;")
$Conn.Open()

$Sql = @"
INSERT INTO alarm_staging (
    timestamp, station, feeder, device, alarm,
    severity, priority, category, assigned_team, status
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"@

$Rows = Import-Csv -Path $CsvPath
$Count = 0

try {
    foreach ($Row in $Rows) {
        $Cmd = $Conn.CreateCommand()
        $Cmd.CommandText = $Sql

        $Ts = if ($UseLiveTimestamps) {
            (Get-Date).ToUniversalTime().ToString("yyyy-MM-dd HH:mm:ss")
        } else {
            $Row.timestamp
        }

        # ODBC positional parameters (?) bind in exact order
        $Values = @(
            $Ts, $Row.station, $Row.feeder, $Row.device, $Row.alarm,
            $Row.severity, $Row.priority, $Row.category, $Row.assigned_team, $Row.status
        )

        foreach ($Val in $Values) {
            $Param = $Cmd.CreateParameter()
            $Param.Value = $Val
            [void]$Cmd.Parameters.Add($Param)
        }

        [void]$Cmd.ExecuteNonQuery()
        $Count++
        Write-Host "[$Count] Inserted: $($Row.station) | $($Row.device) -> $($Row.alarm) ($($Row.severity))"

        Start-Sleep -Milliseconds $DelayMs
    }
    Write-Host "`nDone! Total rows inserted via Windows ODBC: $Count" -ForegroundColor Green
}
finally {
    $Conn.Close()
}