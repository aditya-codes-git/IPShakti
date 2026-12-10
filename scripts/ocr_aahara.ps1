param(
    [Parameter(Mandatory=$true)][string]$ImageDirectory,
    [Parameter(Mandatory=$true)][string]$OutputDirectory
)
# Offline extraction only. OCR artifacts are candidates, never serving evidence.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime] | Out-Null
[Windows.Globalization.Language, Windows.Globalization, ContentType=WindowsRuntime] | Out-Null
$taskMethod = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1
function Await-Result($Operation, $ResultType) {
    $task = $taskMethod.MakeGenericMethod($ResultType).Invoke($null, @($Operation))
    $task.GetAwaiter().GetResult()
}
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('en-US'))
if (-not $engine) { throw 'English Windows OCR is unavailable.' }
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$files = @(Get-ChildItem -LiteralPath $ImageDirectory -Filter '*.png' | Sort-Object Name)
foreach ($imageFile in $files) {
    $number = [int]([regex]::Match($imageFile.BaseName, '(\d+)$').Value)
    $destination = Join-Path $OutputDirectory ('page-{0:D3}.json' -f $number)
    if (Test-Path -LiteralPath $destination) { continue }
    $file = Await-Result ([Windows.Storage.StorageFile]::GetFileFromPathAsync($imageFile.FullName)) ([Windows.Storage.StorageFile])
    $stream = Await-Result ($file.OpenReadAsync()) ([Windows.Storage.Streams.IRandomAccessStreamWithContentType])
    try {
        $decoder = Await-Result ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bitmap = Await-Result ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        try {
            $result = Await-Result ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
            $lines = @($result.Lines | ForEach-Object {
                @{text=$_.Text; words=@($_.Words | ForEach-Object {
                    @{text=$_.Text; x=$_.BoundingRect.X; y=$_.BoundingRect.Y; width=$_.BoundingRect.Width; height=$_.BoundingRect.Height}
                })}
            })
            $payload = @{page=$number; image_sha256=(Get-FileHash -LiteralPath $imageFile.FullName -Algorithm SHA256).Hash.ToLower();
                width=$bitmap.PixelWidth; height=$bitmap.PixelHeight; engine='Windows.Media.Ocr en-US';
                text=$result.Text; lines=$lines; review_status='unreviewed'}
            [IO.File]::WriteAllText($destination, ($payload | ConvertTo-Json -Depth 8), [Text.UTF8Encoding]::new($false))
        } finally { $bitmap.Dispose() }
    } finally { $stream.Dispose() }
    Write-Output ('OCR page {0}/{1}' -f $number, $files.Count)
}
