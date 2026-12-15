<#
.SYNOPSIS
    Monta o .zip da entrega do Moodle.

.DESCRIPTION
    O enunciado pede "os arquivos (codigo-fonte, arquivos de configuracao,
    etc.) do projeto" -- nao pede os dados. E bom que nao peca: o projeto
    inteiro tem 261 MB, dos quais 166 MB sao os .zip brutos do INPE, e o
    Moodle costuma limitar o envio a 50 ou 100 MB.

    Este script monta o pacote em tres tamanhos. O padrao (-Perfil codigo)
    leva codigo, SQL, documentacao e capturas, e deixa os dados de fora --
    dados/brutos/PROVENIENCIA.md vai junto, com a URL e o SHA-256 de cada
    arquivo, entao quem receber baixa e confere que e o mesmo byte.

    Sempre fora: .git, .venv, .env (credenciais), caches do Python.

.EXAMPLE
    .\setup\01_empacota_entrega.ps1
    .\setup\01_empacota_entrega.ps1 -Perfil completo
#>
param(
    # codigo    -> sem dados          (~3 MB)  padrao
    # geopackage-> com dados/tratados (~95 MB) banco recriavel sem internet
    # completo  -> tudo               (~261 MB) nao cabe no Moodle
    [ValidateSet('codigo', 'geopackage', 'completo')]
    [string]$Perfil = 'codigo',
    [string]$Saida
)

$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
if (-not $Saida) {
    $Saida = Join-Path (Split-Path -Parent $raiz) "sbdg-pantanal-$Perfil.zip"
}

# Nunca entram: historico, ambiente virtual, credenciais, cache.
$excluir = @('.git', '.venv', 'venv', '__pycache__', '.pytest_cache', '.env')

$itens = Get-ChildItem -Path $raiz -Force | Where-Object {
    $_.Name -notin $excluir
}

$temporaria = Join-Path $env:TEMP "entrega-sbdg-$(Get-Random)"
New-Item -ItemType Directory -Path $temporaria -Force | Out-Null

try {
    foreach ($item in $itens) {
        Copy-Item $item.FullName -Destination $temporaria -Recurse -Force
    }

    # Caches podem estar aninhados; remove apos a copia.
    Get-ChildItem $temporaria -Recurse -Force -Directory |
        Where-Object { $_.Name -in @('__pycache__', '.pytest_cache') } |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

    $dados = Join-Path $temporaria 'dados'
    switch ($Perfil) {
        'codigo' {
            # Mantem so o PROVENIENCIA.md, que e o que torna o dado rebaixavel.
            $proveniencia = Join-Path $dados 'brutos\PROVENIENCIA.md'
            $guardado = $null
            if (Test-Path $proveniencia) {
                $guardado = Get-Content $proveniencia -Raw -Encoding UTF8
            }
            Remove-Item $dados -Recurse -Force -ErrorAction SilentlyContinue
            if ($guardado) {
                $destino = Join-Path $dados 'brutos'
                New-Item -ItemType Directory -Path $destino -Force | Out-Null
                [IO.File]::WriteAllText(
                    (Join-Path $destino 'PROVENIENCIA.md'),
                    $guardado, (New-Object Text.UTF8Encoding $false))
            }
        }
        'geopackage' {
            # Os GeoPackages bastam para recriar o banco; os .zip do INPE nao.
            Remove-Item (Join-Path $dados 'brutos\terrabrasilis') -Recurse -Force -ErrorAction SilentlyContinue
            Remove-Item (Join-Path $dados 'brutos\queimadas')     -Recurse -Force -ErrorAction SilentlyContinue
        }
        'completo' { }
    }

    if (Test-Path $Saida) { Remove-Item $Saida -Force }
    Compress-Archive -Path (Join-Path $temporaria '*') -DestinationPath $Saida -CompressionLevel Optimal

    $mb = [math]::Round((Get-Item $Saida).Length / 1MB, 1)
    Write-Host ""
    Write-Host "Pacote: $Saida"
    Write-Host "Perfil: $Perfil"
    Write-Host "Tamanho: $mb MB"
    if ($mb -gt 50) {
        Write-Host "AVISO: acima de 50 MB -- confira o limite do Moodle antes de enviar." -ForegroundColor Yellow
    }
}
finally {
    Remove-Item $temporaria -Recurse -Force -ErrorAction SilentlyContinue
}
