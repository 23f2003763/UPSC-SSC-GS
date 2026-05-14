param(
  [Parameter(Mandatory = $true)][string]$PdfPath,
  [Parameter(Mandatory = $true)][string]$OutDir
)

$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Runtime.WindowsRuntime
[Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType = WindowsRuntime] | Out-Null
[Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime] | Out-Null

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

$chapterStarts = @(9, 25, 55, 73, 96, 115, 132, 141, 159, 173, 190, 204, 223, 243, 269)
$resolvedPdf = (Resolve-Path -LiteralPath $PdfPath).Path
if (-not (Test-Path -LiteralPath $OutDir)) {
  New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
}

$file = Await-Operation ([Windows.Storage.StorageFile]::GetFileFromPathAsync($resolvedPdf)) ([Windows.Storage.StorageFile])
$document = Await-Operation ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])

for ($i = 0; $i -lt $chapterStarts.Count; $i++) {
  $pageNumber = $chapterStarts[$i]
  $pdfPage = $document.GetPage($pageNumber - 1)
  $stream = [Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
  try {
    Await-Action ($pdfPage.RenderToStreamAsync($stream))
    $stream.Seek(0) | Out-Null
    $dotNetStream = [System.IO.WindowsRuntimeStreamExtensions]::AsStream($stream)
    $fileName = Join-Path $OutDir ("chapter-{0:D2}.png" -f ($i + 1))
    $output = [System.IO.File]::Open($fileName, [System.IO.FileMode]::Create, [System.IO.FileAccess]::Write)
    try {
      $dotNetStream.CopyTo($output)
    }
    finally {
      $output.Dispose()
    }
    Write-Host "Rendered $fileName from PDF page $pageNumber"
  }
  finally {
    if ($pdfPage) { $pdfPage.Dispose() }
    if ($stream) { $stream.Dispose() }
  }
}
