$folder = "C:\Users\jagam\OneDrive\Escritorio\MVP Certificado\MVP_Certificado_Cremacion_Django\licencia_cremacion\Formatos"
$files = Get-ChildItem -Path $folder -Filter *.docx
$results = @{}
foreach ($file in $files) {
    $tmpZip = "$($file.FullName).zip"
    Copy-Item -Path $file.FullName -Destination $tmpZip -Force
    $tmpDir = "$($file.FullName)_unzipped"
    if (Test-Path $tmpDir) { Remove-Item -Recurse -Force $tmpDir }
    Expand-Archive -Path $tmpZip -DestinationPath $tmpDir -Force
    $docXml = Join-Path $tmpDir 'word\document.xml'
    if (Test-Path $docXml) {
        $xml = Get-Content $docXml -Raw
        # extract text between <w:t> tags
        $texts = [regex]::Matches($xml, '<w:t[^>]*>(.*?)</w:t>') | ForEach-Object { $_.Groups[1].Value }
        $plain = ($texts -join ' ') -replace "\s+", " "
        $results[$file.Name] = $plain.Trim()
    } else {
        $results[$file.Name] = "ERROR: document.xml not found"
    }
    # cleanup
    Remove-Item -Recurse -Force $tmpDir
    Remove-Item $tmpZip -Force
}
$json = $results | ConvertTo-Json -Depth 5
# output to stdout
Write-Output $json
