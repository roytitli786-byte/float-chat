param(
    [Parameter(Mandatory = $true)]
    [string]$Message,
    [int]$MaxRows = 200
)

$body = @{
    message  = $Message
    history  = @()
    max_rows = $MaxRows
} | ConvertTo-Json

$res = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/chat" `
  -Method Post `
  -ContentType "application/json" `
  -Body $body

$res.answer