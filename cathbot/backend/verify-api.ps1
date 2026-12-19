# Python 3.15.2 · 프로젝트 전용 가상환경만 사용한다.
param([string]$PythonPath = (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python315\python.exe'))
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $python = $PythonPath
    $venv = './.venv/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Python 실행 경로를 확인하세요.' }
    $version = & $python -c "import platform; print(platform.python_version())"
    if ($LASTEXITCODE -ne 0 -or $version -ne '3.15.2') { throw "Python 3.15.2 실행을 확인하세요. 감지한 버전 $version" }
    if (-not (Test-Path -LiteralPath './.venv')) {
        & $python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw '가상환경을 생성하지 못했습니다.' }
    }
    if (-not (Test-Path -LiteralPath $venv -PathType Leaf)) { throw '기존 가상환경의 경로를 확인하세요.' }
    $active = & $venv -c "import platform; print(platform.python_version())"
    if ($LASTEXITCODE -ne 0 -or $active -ne '3.15.2') { throw "기존 가상환경의 버전을 확인하세요. 감지한 버전 $active" }
    & $venv --version
    & $venv -m pip install -r requirements-dev.txt
    if ($LASTEXITCODE -ne 0) { throw '패키지 설치 오류를 확인하세요.' }
    & $venv -m pip check
    if ($LASTEXITCODE -ne 0) { throw '패키지 의존성을 확인하세요.' }
    & $venv -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw '테스트 결과를 확인하세요.' }
} finally {
    Pop-Location
}
