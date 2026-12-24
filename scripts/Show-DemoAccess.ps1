param([switch]$Check)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
try {
    $health = Invoke-RestMethod 'http://127.0.0.1:8320/health' -TimeoutSec 8
    if ($health.mock_only -ne $true -or $health.dataset_scope -ne 'SYNTHETIC_NANDED_DISTRICT') { throw 'Wrong environment' }
    $accounts = & "$PSScriptRoot/Get-DemoCredentials.ps1" -ShowPasswords | ConvertFrom-Json
    $roles = @('citizen','officer','regional_admin','auditor')
    foreach ($role in $roles) {
        if (!$accounts.$role.password) { throw 'Unavailable' }
    }
} catch {
    throw 'Start the local synthetic review and use the same Windows account that provisioned the demo.'
}
$form = New-Object Windows.Forms.Form
$form.Text = 'NIVARAN | Private demo access'
$form.ClientSize = '495,200'
$form.StartPosition = 'CenterScreen'
$notice = New-Object Windows.Forms.Label
$notice.SetBounds(18,15,455,35)
$notice.Text = 'Choose a role, select Use demo username on the sign-in page, then hold the button below to see its password. Keep this window off shared screens.'
$choice = New-Object Windows.Forms.ComboBox
$choice.DropDownStyle = 'DropDownList'
$choice.SetBounds(18,57,455,28)
$choice.Items.AddRange(@('Citizen','Officer','Regional Administrator','Auditor'))
$choice.SelectedIndex = 0
$show = New-Object Windows.Forms.Button
$show.SetBounds(18,94,455,34)
$show.Text = 'Hold to reveal (mouse or space)'
$output = New-Object Windows.Forms.TextBox
$output.ReadOnly = $true
$output.ShortcutsEnabled = $false
$output.SetBounds(18,145,455,28)
$hide = { $output.Clear() }
$reveal = { $key = $roles[$choice.SelectedIndex]; $output.Text = $accounts.$key.password }
$show.Add_MouseDown($reveal)
$show.Add_MouseUp($hide)
$show.Add_MouseLeave($hide)
$show.Add_KeyDown({if ($_.KeyCode -eq 'Space') { & $reveal }})
$show.Add_KeyUp($hide)
$show.Add_Leave($hide)
$form.Add_Deactivate($hide)
$choice.Add_SelectedIndexChanged($hide)
$form.Controls.AddRange(@($notice,$choice,$show,$output))
try {
    if ($Check) {
        foreach ($index in 0..3) {
            $choice.SelectedIndex=$index
            & $reveal
            if (!$output.Text) {throw 'No account'}
            & $hide
            if ($output.Text) {throw 'Mask failed'}
        }
        'Four demo entries checked'
    } else { [void]$form.ShowDialog() }
} finally { $form.Dispose() }
