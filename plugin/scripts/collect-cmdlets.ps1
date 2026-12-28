# Collect the parameters of the PowerShell cmdlets installed here, so Misfire can check your notes.
# Run it where the modules are: a server with RSAT also gives ActiveDirectory and GroupPolicy.
#   powershell -NoProfile -ExecutionPolicy Bypass -File collect-cmdlets.ps1 -Output cmdlets.json
# It only reads command definitions. It runs none of them.
param(
    [string]$Output = 'cmdlets.json',
    [string[]]$Module = @(
        'Microsoft.PowerShell.*', 'CimCmdlets', 'NetTCPIP', 'NetSecurity', 'DnsClient', 'SmbShare', 'ScheduledTasks', 'Defender',
        'AppLocker', 'BitsTransfer', 'Microsoft.WSMan.Management', 'PKI', 'ActiveDirectory', 'GroupPolicy', 'DnsServer', 'SqlServer'
    )
)
$common = [Management.Automation.PSCmdlet]::CommonParameters + [Management.Automation.PSCmdlet]::OptionalCommonParameters
$cmdlets = [ordered]@{}
$names = @('Microsoft.PowerShell.Core') + @(Get-Module -ListAvailable $Module | Select-Object -ExpandProperty Name -Unique)
foreach ($name in $names) {
    foreach ($command in Get-Command -Module $name -CommandType Cmdlet, Function -ErrorAction SilentlyContinue) {
        if ($command.Name -notmatch '^\w+-\w+$') { continue }
        $parameters = foreach ($p in $command.Parameters.Values) {
            if ($p.Name -notin $common) { "-$($p.Name)"; $p.Aliases | ForEach-Object { "-$_" } }
        }
        $cmdlets[$command.Name] = @($parameters | Sort-Object -Unique)
    }
}
$os = (Get-CimInstance Win32_OperatingSystem).Caption
$result = [ordered]@{
    format = 1; collected = (Get-Date -Format 'yyyy-MM-dd'); system = "$os, PowerShell $($PSVersionTable.PSVersion.Major).$($PSVersionTable.PSVersion.Minor)"
    cmdlets = $cmdlets
}
[IO.File]::WriteAllText((Join-Path (Get-Location) $Output), ($result | ConvertTo-Json -Depth 4 -Compress), (New-Object Text.UTF8Encoding $false))
Write-Host "$($cmdlets.Count) cmdlets written to $Output"
