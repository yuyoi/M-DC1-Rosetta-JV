# Puts the panel on the house Wi-Fi, over USB. Asks for the name and password, stores them only in the ESP.
# .\tools\home_wifi.ps1            (-Clear forgets the network, -Test tries the USB line with a made-up network and forgets it again)
param([string]$Port = "", [switch]$Clear, [switch]$Test)
if (-not $Port) { $Port = (Get-CimInstance Win32_PnPEntity | Where-Object { $_.DeviceID -match 'VID_303A' -and $_.Name -match '\(COM\d+\)' } | Select-Object -First 1).Name -replace '.*\((COM\d+)\).*', '$1' }
if (-not $Port) { "No ESP found on USB."; exit 1 }
if ($Clear) { $lines = @("home`tclear") }
elseif ($Test) { $lines = @("home`t1`ttest-network`tnot-a-login", "home`tclear") }
else {
  $name = Read-Host "Wi-Fi name (2.4 GHz)"
  $pass = [Net.NetworkCredential]::new("", (Read-Host "Password" -AsSecureString)).Password
  $lines = @("home`t1`t$name`t$pass")
}
function Open-Port { $p = [IO.Ports.SerialPort]::new($Port, 115200); $p.DtrEnable = $false; $p.RtsEnable = $false; $p.Encoding = [Text.Encoding]::UTF8; $p.Open(); $p }
$p = $null; $end = [DateTime]::Now.AddSeconds(10)
while (-not $p) { try { $p = Open-Port } catch { if ([DateTime]::Now -gt $end) { "Can't open $Port. Is another program using it?"; exit 1 }; Start-Sleep -Milliseconds 300 } }
Start-Sleep 6                                                     # opening the port restarts the ESP
$got = ""; $wait = if ($Clear -or $Test) { 3 } else { 30 }
foreach ($l in $lines) {
  $p.Write("$l`n"); $end = [DateTime]::Now.AddSeconds($wait)
  while ([DateTime]::Now -lt $end) { $got += $p.ReadExisting(); if ($got -match 'home: connected.*\n|home: forgotten') { break }; Start-Sleep -Milliseconds 200 }
}
$p.Close()
$home_lines = $got -split "`r?`n" | Where-Object { $_ -match '^home:' }
if ($home_lines) { $home_lines } else { "No answer from the ESP."; exit 1 }
if (-not ($Clear -or $Test) -and $got -notmatch 'home: connected') { "It did not connect. Check the name and password, and that it is 2.4 GHz."; exit 1 }
