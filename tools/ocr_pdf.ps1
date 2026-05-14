param(
  [Parameter(Mandatory = $true)][string]$PdfPath,
  [Parameter(Mandatory = $true)][string]$OutPath,
  [int]$StartPage = 1,
  [int]$EndPage = 0
)

$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Runtime.WindowsRuntime
[Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime] | Out-Null
[Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType = WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine, Windows.Media.Ocr, ContentType = WindowsRuntime] | Out-Null
[Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime] | Out-Null

function Await-Operation($Operation, $ResultType) {
  $method = ([System.WindowsRuntimeSystemExtensions].GetMethods() |
    Where-Object {
      $_.Name -eq "AsTask" -and
      $_.IsGenericMethod -and
      $_.GetParameters().Count -eq 1 -and
      $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
    })[0].MakeGenericMethod($ResultType)

  $task = $method.Invoke($null, @($Operation))
  $task.Wait()
  return $task.Result
}

function Await-Action($Operation) {
  $method = ([System.WindowsRuntimeSystemExtensions].GetMethods() |
    Where-Object {
      $_.Name -eq "AsTask" -and
      -not $_.IsGenericMethod -and
      $_.GetParameters().Count -eq 1
    })[0]

  $task = $method.Invoke($null, @($Operation))
  $task.Wait() | Out-Null
}

$resolvedPdf = (Resolve-Path -LiteralPath $PdfPath).Path
$outDir = Split-Path -Parent $OutPath
if ($outDir -and -not (Test-Path -LiteralPath $outDir)) {
  New-Item -ItemType Directory -Force -Path $outDir | Out-Null
}

$file = Await-Operation ([Windows.Storage.StorageFile]::GetFileFromPathAsync($resolvedPdf)) ([Windows.Storage.StorageFile])
$document = Await-Operation ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new("en-US"))
if (-not $engine) {
  throw "English OCR engine is not available on this Windows installation."
}

$lastPage = if ($EndPage -gt 0) { [Math]::Min($EndPage, [int]$document.PageCount) } else { [int]$document.PageCount }
$pages = New-Object System.Collections.Generic.List[object]

if (Test-Path -LiteralPath $OutPath) {
  $existing = Get-Content -LiteralPath $OutPath -Raw | ConvertFrom-Json
  foreach ($page in $existing.pages) {
    $pages.Add($page)
  }
}

$done = @{}
foreach ($page in $pages) {
  $done[[int]$page.page] = $true
}

for ($pageNumber = $StartPage; $pageNumber -le $lastPage; $pageNumber++) {
  if ($done.ContainsKey($pageNumber)) {
    continue
  }

  $pdfPage = $document.GetPage($pageNumber - 1)
  $stream = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
  try {
    Await-Action ($pdfPage.RenderToStreamAsync($stream))
    $stream.Seek(0) | Out-Null
    $decoder = Await-Operation ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Await-Operation ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $result = Await-Operation ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])

    $pages.Add([pscustomobject]@{
      page = $pageNumber
      text = $result.Text
    })
  }
  finally {
    if ($pdfPage) { $pdfPage.Dispose() }
    if ($stream) { $stream.Dispose() }
  }

  if ($pageNumber % 10 -eq 0 -or $pageNumber -eq $lastPage) {
    $payload = [pscustomobject]@{
      source = $resolvedPdf
      pageCount = [int]$document.PageCount
      generatedAt = (Get-Date).ToString("o")
      pages = $pages | Sort-Object page
    }
    $payload | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $OutPath -Encoding UTF8
    Write-Host "OCR checkpoint: page $pageNumber / $lastPage"
  }
}

$payload = [pscustomobject]@{
  source = $resolvedPdf
  pageCount = [int]$document.PageCount
  generatedAt = (Get-Date).ToString("o")
  pages = $pages | Sort-Object page
}
$payload | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $OutPath -Encoding UTF8
Write-Host "OCR complete: $($pages.Count) pages written to $OutPath"
