# Open the report in Word, refresh the table of contents and page numbers, save, and export a PDF.
param([string]$Docx = "$PSScriptRoot\..\FORMVISION_AI_Project_Report.docx")

$docxPath = (Resolve-Path $Docx).Path
$pdfPath = [System.IO.Path]::ChangeExtension($docxPath, ".pdf")
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($docxPath)
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    $doc.Fields.Update() | Out-Null
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    $doc.Save()
    $doc.ExportAsFixedFormat($pdfPath, 17)
    "Pages: " + $doc.ComputeStatistics(2)
    $doc.Close([ref]0)
} finally {
    $word.Quit()
}
"Saved $docxPath"
"Exported $pdfPath"
