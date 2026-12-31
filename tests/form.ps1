# A small WinForms window. Each press adds a line to the file given as the first argument.
param([string]$Log)
Add-Type -AssemblyName System.Windows.Forms
$form = New-Object Windows.Forms.Form
$form.Text = 'findpress test form'
$form.Width = 500; $form.Height = 300
function Note($what) { Add-Content -Path $Log -Value $what -Encoding utf8 }
$button = New-Object Windows.Forms.Button
$button.Text = 'Send report'; $button.Top = 60; $button.Width = 160
$button.Add_Click({ Note 'button' })
$check = New-Object Windows.Forms.CheckBox
$check.Text = 'Keep a copy'; $check.Top = 100; $check.Width = 160
$check.Add_CheckedChanged({ Note 'check' })
$file = New-Object Windows.Forms.MenuItem 'File'
$export = New-Object Windows.Forms.MenuItem 'Export as PDF'
$export.Add_Click({ Note 'menu' })
[void]$file.MenuItems.Add($export)
$form.Menu = New-Object Windows.Forms.MainMenu
[void]$form.Menu.MenuItems.Add($file)
$form.Controls.AddRange(@($button, $check))
[void]$form.ShowDialog()
