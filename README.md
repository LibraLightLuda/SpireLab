# SpireLab

Slay the Spire 2의 싱글 플레이용 AI 전략 오버레이와 로컬 강화학습 도구입니다. 현재 선택지와 전투 상태를 읽어 추천 행동을 표시합니다. 게임 조작은 플레이어가 합니다.

## Windows 설치

[GitHub Releases](https://github.com/LibraLightLuda/SpireLab/releases/latest)에서 **SpireLab-Setup-0.3.exe**를 내려받아 실행하세요. Steam Windows x64 버전 **v0.111.1 (cc1f9462)**과 인터넷 연결이 필요합니다. 설치 과정에서 공개 모델과 PyTorch를 내려받습니다. 설치 파일은 코드 서명 없이 배포합니다.

게임에서 SpireLab만 켜고 재시작하면 일반 세이브를 사용합니다. 오버레이에서 **일반 세이브 · 원본**을 확인할 수 있습니다. 이 상태에서 게임의 런 포기와 프로필 삭제는 일반 세이브에 반영됩니다. 다른 모드와 함께 사용하면 게임의 모드 세이브 경로를 적용합니다.

## 소스에서 빌드

Windows에서 Git, Python 3.13, .NET SDK와 위 Steam 게임 버전을 준비한 뒤 PowerShell에서 아래 명령을 실행하세요. CPU 환경에서는 첫 명령에 `-Cpu`를 추가하세요.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Setup
.\SpireLab.cmd
```

게임 설치 경로를 직접 지정하려면 첫 명령에 `-Game`과 경로를 추가하세요. 게임 실행 파일과 리소스는 본인이 설치한 게임에서 읽습니다. AlphaDefect의 MIT 라이선스와 별도 자료 범위는 [서드파티 고지](third-party/AlphaDefect/NOTICE.md)에서 확인할 수 있습니다. SpireLab은 Mega Crit의 공식 도구가 아닙니다.

[한국어 사용 설명서](README_KO.md) · [검증 기록](VERIFICATION.md) · [기술 및 출처](RESEARCH.md)
