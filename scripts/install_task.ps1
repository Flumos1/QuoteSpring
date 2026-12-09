# QuoteSpring — регистрация Scheduled Task (Windows Task Scheduler)
#
# Использование:
#   .\scripts\install_task.ps1 [-IntervalMinutes 60]
#
# Удаление задачи:
#   Unregister-ScheduledTask -TaskName 'QuoteSpring-Collect' -Confirm:$false

param(
    [int]$IntervalMinutes = 60
)

$TaskName  = 'QuoteSpring-Collect'
$WorkDir   = 'H:\QuoteSpring'
$PythonExe = (Get-Command python).Source
$Script    = Join-Path $WorkDir 'tools\scheduled_collect.py'

$Action  = New-ScheduledTaskAction `
    -Execute $PythonExe `
    -Argument $Script `
    -WorkingDirectory $WorkDir

$Trigger = New-ScheduledTaskTrigger `
    -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes) `
    -Once -At (Get-Date)

$Settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 10) `
    -RestartCount 1 `
    -RestartInterval (New-TimeSpan -Minutes 5)

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -RunLevel Limited `
    -Force

Write-Host "Задача '$TaskName' зарегистрирована (каждые $IntervalMinutes мин)."
Write-Host "Удалить: Unregister-ScheduledTask -TaskName '$TaskName' -Confirm:`$false"
