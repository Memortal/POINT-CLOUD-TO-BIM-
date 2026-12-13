$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
dotnet build -c Release
if ($LASTEXITCODE) { throw 'Build failed' }
$path = Join-Path $env:APPDATA 'Autodesk\Revit\Addins\2027'
New-Item -Path $path -ItemType Directory -Force | Out-Null
$dll = [System.Security.SecurityElement]::Escape((Resolve-Path 'bin\Release\net10.0-windows\Memo.dll').Path)
@"
<RevitAddIns><AddIn Type="Command">
<Text>MEMO | Create scan model</Text>
<Assembly>$dll</Assembly>
<AddInId>6CC84EB8-B36B-4F6B-AB9B-DD55B23A995A</AddInId>
<FullClassName>Memo.Command</FullClassName><VendorId>MEMO</VendorId>
</AddIn></RevitAddIns>
"@ | Set-Content -Path (Join-Path $path 'MemoScan.addin') -Encoding UTF8
