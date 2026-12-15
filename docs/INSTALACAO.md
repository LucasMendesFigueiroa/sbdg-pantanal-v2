# Instalação do ambiente (Windows 11)
Dois instaladores resolvem tudo — o *bundle* do PostGIS já traz o GDAL, então **o OSGeo4W não é
necessário**.

---

## Passo 1 — PostgreSQL

Baixe o instalador interativo da EDB:
<https://www.enterprisedb.com/downloads/postgres-postgresql-downloads>

Versões oferecidas hoje para Windows x86-64: **19.0, 18.7, 17.12, 16.16, 15.20,
14.25**. O arquivo segue o padrão `postgresql-<versão>-2-windows-x64.exe`.

> **Recomendação: PostgreSQL 18.7.** O 19.0 saiu em 19/11/2026, há pouco mais de
> uma semana — para um trabalho de disciplina não compensa ser o primeiro a achar
> um problema nele. O 18.7 é maduro e tem *bundle* PostGIS 3.7.0 disponível.
> Qualquer versão de 16 a 19 funciona com esta base.

Durante a instalação:

- anote a **senha do usuário `postgres`** — ela será pedida em todo comando;
- mantenha a porta padrão **5432**;
- **locale/encoding:** deixe o padrão; o importante é o banco ficar em **UTF-8**
  (confirmado depois por `SHOW server_encoding;`);
- o Stack Builder oferecido ao final **pode ser dispensado** — o Passo 2 instala
  o PostGIS de forma mais direta.

---

## Passo 2 — PostGIS (e GDAL junto)

Baixe o *bundle* correspondente à sua versão do PostgreSQL:
<https://postgis.net/documentation/getting_started/install_windows/released_versions/>

| PostgreSQL | Instalador |
|---|---|
| 19 | `postgis-bundle-pg19x64-setup-3.7.0-4.exe` |
| **18** | **`postgis-bundle-pg18x64-setup-3.7.0-2.exe`** |
| 17 | `postgis-bundle-pg17x64-setup-3.7.0-1.exe` |
| 16 | `postgis-bundle-pg16x64-setup-3.7.0-1.exe` |

A página indica que o *bundle* 3.7.0 inclui **GDAL 3.13.1**. Instale-o no mesmo
diretório do PostgreSQL (o instalador detecta sozinho).

> Alternativa: Stack Builder → *Spatial Extensions*, caminho também citado pela
> documentação do PostGIS. O *bundle* direto é mais previsível.

---

## Passo 3 — Colocar no PATH

Os binários ficam em `C:\Program Files\PostgreSQL\18\bin` (ajuste o `18`).
No PowerShell, **como administrador**:

```powershell
$bin = 'C:\Program Files\PostgreSQL\18\bin'
[Environment]::SetEnvironmentVariable(
  'Path',
  [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + $bin,
  'Machine'
)
```

---

## Passo 4 — Conferir

```bash
psql --version
ogr2ogr --version
```

Esperado: `psql (PostgreSQL) 18.7` e `GDAL 3.13.1, released ...`.

> **Se `ogr2ogr` não for encontrado:** o *bundle* do PostGIS instala as
> bibliotecas do GDAL, mas nem toda versão expõe os utilitários de linha de
> comando no `bin`. Procure primeiro:
>
> ```bash
> ls "/c/Program Files/PostgreSQL/18/bin" | grep -i ogr
> ```
>
> Se não houver `ogr2ogr.exe`, instale o GDAL pelo OSGeo4W
> (<https://trac.osgeo.org/osgeo4w/>, instalador `osgeo4w-setup.exe`, pacote
> `gdal`) e acrescente `C:\OSGeo4W\bin` ao PATH. **Atenção:** não consegui
> verificar essa página (HTTP 403 para acesso automatizado), então confirme o
> nome do instalador no site antes de baixar.

Anote as versões reais — elas são **exigidas no README** pelo enunciado (p.3):

```bash
psql -U postgres -c "SELECT version();"
psql -U postgres -c "SELECT postgis_full_version();"
```

---

## Problema conhecido — `could not load library "postgis-3.dll": unknown error 126`

Sintoma: o servidor sobe, `psql` conecta, mas **qualquer** chamada a uma função
do PostGIS falha com `unknown error 126` — o código do Windows para "módulo
dependente não encontrado".

Causa: `postgis-3.dll` depende de `libgdal` → `libproj_9` → `libcurl`, e o
`libcurl.dll` do *bundle* importa **`libbrotlidec.dll`** e
**`libnghttp2-14.dll`**, que o instalador não coloca em `bin`. Enquanto algum
outro diretório do `PATH` fornecer essas duas — o Git para Windows as traz em
`C:\Program Files\Git\ucrt64\bin` — tudo funciona, e quebra assim que o servidor
é iniciado de um terminal com `PATH` diferente. O erro é, por natureza,
**intermitente**, o que torna o diagnóstico enganoso.

Correção, deixando a instalação autossuficiente:

```powershell
$bin = 'C:\Program Files\PostgreSQL\18\bin'    # ajuste o caminho
Copy-Item "$bin\postgisgui\libbrotlidec.dll"    $bin
Copy-Item "$bin\postgisgui\libbrotlicommon.dll" $bin
Copy-Item 'C:\Program Files\Git\ucrt64\bin\libnghttp2-14.dll' $bin
```

As duas primeiras vêm do próprio *bundle* (subpasta `postgisgui`); a terceira é
a mesma build MSYS2/ucrt64 que o *bundle* usa. Depois disso,
`SELECT postgis_lib_version();` responde com qualquer `PATH`.

> Para achar a dependência que falta em um caso parecido, carregue cada DLL de
> `bin` isoladamente — a que não carregar é a culpada:
>
> ```python
> import os, ctypes, glob
> b = r'C:\Program Files\PostgreSQL\18\bin'
> for p in glob.glob(os.path.join(b, '*.dll')):
>     try:
>         with os.add_dll_directory(b): ctypes.WinDLL(p)
>     except OSError:
>         print('falha:', os.path.basename(p))
> ```

---

## Passo 5 — Criar o banco

```bash
createdb -U postgres pantanal
psql -U postgres -d pantanal -c "CREATE EXTENSION postgis;"
psql -U postgres -d pantanal -c "SELECT postgis_version();"
```

---

## Sequência completa depois de instalado

```
! bash scripts/01_coleta_terrabrasilis.sh
! python scripts/02_coleta_queimadas.py 202608 202609 202610
! bash scripts/03_preparo.sh
! psql -U postgres -d pantanal -f sql/schema.sql
! psql -U postgres -d pantanal -c "CREATE SCHEMA IF NOT EXISTS staging;"
! ogr2ogr -f PostgreSQL "PG:dbname=pantanal user=postgres" dados/tratados/pantanal.gpkg -lco SCHEMA=staging -lco GEOMETRY_NAME=geom -lco FID=gid -a_srs EPSG:4674 -overwrite -progress
! psql -U postgres -d pantanal -f sql/carga.sql
! psql -U postgres -d pantanal -f sql/validacao.sql
```

Para evitar digitar a senha a cada comando, crie
`%APPDATA%\postgresql\pgpass.conf` com uma linha
`localhost:5432:*:postgres:SUA_SENHA`.
