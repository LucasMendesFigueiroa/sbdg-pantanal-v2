<#
.SYNOPSIS
    Recria do zero o banco geografico do Projeto Pratico CSI803.

.DESCRIPTION
    Encadeia os passos que antes eram manuais no README: cria o banco, instala
    o PostGIS, aplica o esquema, carrega os dois GeoPackages em staging via
    ogr2ogr, move para as tabelas definitivas, instala as restricoes de
    integridade espaciais e valida o resultado.

    Idempotente: com -Force derruba o banco existente e refaz tudo.

.PARAMETER Banco
    Nome do banco a criar. Padrao: pantanal.

.PARAMETER Usuario
    Usuario do PostgreSQL. Padrao: postgres.

.PARAMETER PgBin
    Pasta dos binarios do PostgreSQL. Detectada automaticamente se omitida.

.PARAMETER Force
    Derruba o banco se ele ja existir, em vez de abortar.

.EXAMPLE
    .\setup\00_recria_banco.ps1 -Force

.NOTES
    A senha vem de PGPASSWORD ou do pgpass.conf do usuario. Nenhuma senha e
    gravada neste script.
#>
[CmdletBinding()]
param(
    [string] $Banco   = 'pantanal',
    [string] $Usuario = 'postgres',
    [string] $PgBin   = '',
    [switch] $Force
)

$ErrorActionPreference = 'Stop'

# -----------------------------------------------------------------------------
# Encoding: sem isto a carga falha nos nomes acentuados das unidades de
# conservacao, porque o cliente assume a pagina de codigo do console (WIN1252).
# -----------------------------------------------------------------------------
$env:PGCLIENTENCODING = 'UTF8'

$raiz     = Split-Path -Parent $PSScriptRoot
$dirSql   = Join-Path $raiz 'sql'
$dirDados = Join-Path $raiz 'dados\tratados'
$dirDocs  = Join-Path $raiz 'docs'

# -----------------------------------------------------------------------------
# Localizar os binarios
# -----------------------------------------------------------------------------
if (-not $PgBin) {
    $candidatos = Get-ChildItem 'C:\Program Files\PostgreSQL' -Directory -ErrorAction SilentlyContinue |
                  Sort-Object { [int]($_.Name -replace '\D', '') } -Descending
    foreach ($c in $candidatos) {
        $tentativa = Join-Path $c.FullName 'bin'
        if (Test-Path (Join-Path $tentativa 'psql.exe')) { $PgBin = $tentativa; break }
    }
}
if (-not $PgBin -or -not (Test-Path (Join-Path $PgBin 'psql.exe'))) {
    throw "psql.exe nao encontrado. Informe a pasta com -PgBin 'C:\Program Files\PostgreSQL\19\bin'."
}

$psql     = Join-Path $PgBin 'psql.exe'
$createdb = Join-Path $PgBin 'createdb.exe'
$dropdb   = Join-Path $PgBin 'dropdb.exe'

foreach ($exe in @($createdb, $dropdb)) {
    if (-not (Test-Path $exe)) { throw "Binario nao encontrado: $exe" }
}

# -----------------------------------------------------------------------------
# Localizar um ogr2ogr que tenha o driver PostgreSQL.
#
# O GDAL que acompanha o bundle do PostGIS para o PG19 vem SEM esse driver
# (traz apenas PGDUMP), entao procuramos tambem nas instalacoes de QGIS e
# OSGeo4W. Se nenhum servir, o script cai para a rota PGDump + psql, que usa
# so o que o bundle oferece -- mais lenta, porem sempre disponivel.
# -----------------------------------------------------------------------------
function Test-DriverPostgreSQL {
    param([string] $Exe)
    if (-not (Test-Path $Exe)) { return $false }
    try {
        $saida = & $Exe --formats 2>&1
        return [bool]($saida | Select-String -Pattern '^\s*PostgreSQL\s' -Quiet)
    } catch {
        return $false
    }
}

$candidatosOgr = @(Join-Path $PgBin 'ogr2ogr.exe')
$candidatosOgr += (Get-ChildItem 'C:\Program Files\QGIS*\bin\ogr2ogr.exe' -ErrorAction SilentlyContinue |
                   ForEach-Object { $_.FullName })
$candidatosOgr += @('C:\OSGeo4W\bin\ogr2ogr.exe', 'C:\OSGeo4W64\bin\ogr2ogr.exe')
$noPath = Get-Command ogr2ogr.exe -ErrorAction SilentlyContinue
if ($noPath) { $candidatosOgr += $noPath.Source }

$ogr2ogr = $null
foreach ($c in ($candidatosOgr | Select-Object -Unique)) {
    if (Test-DriverPostgreSQL $c) { $ogr2ogr = $c; break }
}

if ($ogr2ogr) {
    Write-Host "ogr2ogr   : $ogr2ogr (driver PostgreSQL)"
} else {
    $ogrFallback = Join-Path $PgBin 'ogr2ogr.exe'
    if (-not (Test-Path $ogrFallback)) {
        throw 'Nenhum ogr2ogr encontrado. Instale o bundle do PostGIS ou o QGIS.'
    }
    Write-Host "ogr2ogr   : $ogrFallback (sem driver PostgreSQL -- usando a rota PGDump + psql)"
}

Write-Host "Binarios  : $PgBin"
Write-Host "Projeto   : $raiz"
Write-Host "Banco     : $Banco (usuario $Usuario)"
Write-Host ''

# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
function Invoke-Psql {
    param(
        [Parameter(Mandatory)] [string] $Rotulo,
        [string] $Arquivo,
        [string] $Comando,
        [string] $BancoAlvo = $Banco,
        [string] $SaidaPara
    )
    Write-Host "-> $Rotulo"

    $argumentos = @('-v', 'ON_ERROR_STOP=1', '-U', $Usuario, '-d', $BancoAlvo)
    if ($Arquivo) { $argumentos += @('-f', $Arquivo) }
    if ($Comando) { $argumentos += @('-c', $Comando) }

    if ($SaidaPara) {
        # Out-File -Encoding utf8 grava BOM no PowerShell 5.1; o BOM polui o
        # diff e atrapalha quem le o relatorio com ferramenta de texto.
        $linhas = & $psql @argumentos
        [IO.File]::WriteAllLines($SaidaPara, $linhas, (New-Object Text.UTF8Encoding $false))
    } else {
        & $psql @argumentos
    }
    if ($LASTEXITCODE -ne 0) { throw "Falhou: $Rotulo (psql saiu com $LASTEXITCODE)" }
}

function Test-Banco {
    $existe = & $psql -U $Usuario -d postgres -tAc `
        "SELECT 1 FROM pg_database WHERE datname = '$Banco'"
    if ($LASTEXITCODE -ne 0) { throw 'Nao foi possivel falar com o servidor PostgreSQL.' }
    return ($existe -eq '1')
}

# -----------------------------------------------------------------------------
# 1. Banco
# -----------------------------------------------------------------------------
if (Test-Banco) {
    if (-not $Force) {
        throw "O banco '$Banco' ja existe. Use -Force para derruba-lo e recriar."
    }
    Write-Host "-> derrubando o banco '$Banco' existente"
    & $dropdb -U $Usuario --force $Banco
    if ($LASTEXITCODE -ne 0) { throw "Falhou ao derrubar o banco '$Banco'." }
}

Write-Host "-> criando o banco '$Banco'"
& $createdb -U $Usuario -E UTF8 $Banco
if ($LASTEXITCODE -ne 0) { throw "Falhou ao criar o banco '$Banco'." }

Invoke-Psql -Rotulo 'instalando a extensao PostGIS' -Comando 'CREATE EXTENSION IF NOT EXISTS postgis;'

# -----------------------------------------------------------------------------
# 2. Esquema
# -----------------------------------------------------------------------------
Invoke-Psql -Rotulo 'aplicando sql/schema.sql' -Arquivo (Join-Path $dirSql 'schema.sql')

# -----------------------------------------------------------------------------
# 3. Staging via ogr2ogr
# -----------------------------------------------------------------------------
Invoke-Psql -Rotulo 'criando o schema staging' -Comando 'CREATE SCHEMA IF NOT EXISTS staging;'

# ATENCAO -- por que cada camada e carregada individualmente e com -nln.
#
# O caminho "obvio" (um ogr2ogr por GeoPackage, com -lco SCHEMA=staging) esta
# ERRADO e destroi a base: o GDAL resolve o nome da camada pelo search_path,
# encontra a tabela homonima que o schema.sql acabou de criar em public e,
# com -overwrite, DERRUBA a tabela definitiva para recria-la. Com -append ele
# ignora as -lco (avisa "Layer creation options ignored") e insere direto na
# tabela definitiva, violando os NOT NULL.
#
# A unica forma inequivoca de dizer "escreva em staging" e nomear o destino
# com -nln staging.<camada>. Dai a carga camada a camada.
$camadas = @(
    @{ Gpkg = 'pantanal.gpkg';             Camada = 'estado'              },
    @{ Gpkg = 'pantanal.gpkg';             Camada = 'municipio'           },
    @{ Gpkg = 'pantanal.gpkg';             Camada = 'limite_bioma'        },
    @{ Gpkg = 'pantanal.gpkg';             Camada = 'unidade_conservacao' },
    @{ Gpkg = 'pantanal.gpkg';             Camada = 'terra_indigena'      },
    @{ Gpkg = 'pantanal.gpkg';             Camada = 'desmatamento_anual'  },
    @{ Gpkg = 'pantanal.gpkg';             Camada = 'foco_calor'          },
    @{ Gpkg = 'pantanal_hidrografia.gpkg'; Camada = 'hidrografia'         }
)

foreach ($nomeGpkg in ($camadas | ForEach-Object { $_.Gpkg } | Select-Object -Unique)) {
    $caminho = Join-Path $dirDados $nomeGpkg
    if (-not (Test-Path $caminho)) { throw "GeoPackage nao encontrado: $caminho" }
}

$lco = @('-lco', 'GEOMETRY_NAME=geom', '-lco', 'FID=gid')

if ($ogr2ogr) {
    # Rota direta: ogr2ogr escreve no PostGIS.
    $conexao = "PG:dbname=$Banco user=$Usuario"
    foreach ($c in $camadas) {
        $caminho = Join-Path $dirDados $c.Gpkg
        Write-Host "-> ogr2ogr: $($c.Camada)  <-  $($c.Gpkg)"
        & $ogr2ogr -f PostgreSQL $conexao $caminho $c.Camada `
            -nln "staging.$($c.Camada)" @lco -a_srs EPSG:4674 -overwrite
        if ($LASTEXITCODE -ne 0) { throw "ogr2ogr falhou na camada $($c.Camada)" }
    }
} else {
    # Rota alternativa: gerar SQL com o driver PGDump e aplicar com psql.
    # Os .sql intermediarios sao grandes; vao para o TEMP e saem ao final.
    $tmp = Join-Path $env:TEMP "sbdg-pantanal-pgdump-$PID"
    New-Item -ItemType Directory -Path $tmp -Force | Out-Null
    try {
        foreach ($c in $camadas) {
            $caminho = Join-Path $dirDados $c.Gpkg
            $sqlOut  = Join-Path $tmp "$($c.Camada).sql"
            Write-Host "-> PGDump: $($c.Camada)  <-  $($c.Gpkg)"
            & $ogrFallback -f PGDump $sqlOut $caminho $c.Camada `
                -nln "staging.$($c.Camada)" @lco -a_srs EPSG:4674
            if ($LASTEXITCODE -ne 0) { throw "ogr2ogr/PGDump falhou na camada $($c.Camada)" }

            Invoke-Psql -Rotulo "aplicando $($c.Camada).sql" -Arquivo $sqlOut
        }
    } finally {
        Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

# Rede de seguranca: o schema.sql cria 10 tabelas em public. Se alguma sumiu,
# foi o ogr2ogr que a derrubou -- aborta antes que a carga mascare o estrago.
$faltando = & $psql -U $Usuario -d $Banco -tAc @'
SELECT string_agg(t.nome, ', ' ORDER BY t.nome)
  FROM (VALUES ('estado'),('municipio'),('limite_bioma'),('unidade_conservacao'),
               ('terra_indigena'),('desmatamento_anual'),('hidrografia'),
               ('foco_calor'),('classe_ocupacao'),('satelite')) AS t(nome)
 WHERE to_regclass('public.' || t.nome) IS NULL;
'@
if ($faltando) {
    throw "Tabelas definitivas ausentes apos o staging: $faltando. O ogr2ogr sobrescreveu public -- verifique os -nln."
}

# -----------------------------------------------------------------------------
# 4. Carga, restricoes e validacao
# -----------------------------------------------------------------------------
Invoke-Psql -Rotulo 'aplicando sql/carga.sql (staging -> definitivo)' `
            -Arquivo (Join-Path $dirSql 'carga.sql')

Invoke-Psql -Rotulo 'aplicando sql/app_edicao.sql (suporte a entrada de dados)' `
            -Arquivo (Join-Path $dirSql 'app_edicao.sql')

# Leva alguns minutos: recorta 37.152 poligonos contra os municipios e os
# cruza com 35.061 corpos d'agua. E o preco de a aplicacao responder na hora.
Invoke-Psql -Rotulo 'construindo as visoes materializadas (alguns minutos)' `
            -Arquivo (Join-Path $dirSql 'app_agregados.sql') `
            -SaidaPara (Join-Path $dirDocs 'validacao_agregados.txt')

Invoke-Psql -Rotulo 'instalando as restricoes espaciais R1/R4/R8/RT' `
            -Arquivo (Join-Path $dirSql 'restricoes_espaciais.sql') `
            -SaidaPara (Join-Path $dirDocs 'validacao_restricoes.txt')

Invoke-Psql -Rotulo 'validando a carga' `
            -Arquivo (Join-Path $dirSql 'validacao.sql') `
            -SaidaPara (Join-Path $dirDocs 'validacao.txt')

# -----------------------------------------------------------------------------
# 5. Resumo
# -----------------------------------------------------------------------------
Write-Host ''
Write-Host 'Contagens finais:'
Invoke-Psql -Rotulo 'contagem por tabela' -Comando @'
SELECT 'estado'               AS tabela, count(*) FROM estado
UNION ALL SELECT 'municipio',            count(*) FROM municipio
UNION ALL SELECT 'limite_bioma',         count(*) FROM limite_bioma
UNION ALL SELECT 'unidade_conservacao',  count(*) FROM unidade_conservacao
UNION ALL SELECT 'terra_indigena',       count(*) FROM terra_indigena
UNION ALL SELECT 'desmatamento_anual',   count(*) FROM desmatamento_anual
UNION ALL SELECT 'hidrografia',          count(*) FROM hidrografia
UNION ALL SELECT 'foco_calor',           count(*) FROM foco_calor
ORDER BY 1;
'@

Write-Host ''
Write-Host "Banco '$Banco' recriado. Relatorios em docs\validacao.txt e docs\validacao_restricoes.txt."
