# SpireLab

Slay the Spire 2의 싱글 및 멀티플레이용 AI 전략 오버레이와 로컬 강화학습 도구입니다. 현재 선택지와 전투 상태를 읽어 추천 행동을 표시합니다. 게임 조작은 플레이어가 합니다.

v0.5.3에서는 멀티플레이 추천, 지도 경로 미리보기, 실제 버튼 번호가 표시되는 이벤트 설명, 드로우 비용을 고려한 카드 순서를 확인할 수 있습니다. 카드 순서 번호는 비용 표시가 보이도록 오른쪽 위에 배치됩니다.

## Windows 설치

**SpireLab-OneClick-0.5.3.exe**를 실행하면 Steam 경로를 찾고 자동으로 설치합니다. Steam Windows x64 버전 **v0.111.1 (cc1f9462)**과 인터넷 연결이 필요합니다. 설치 과정에서 공개 모델과 PyTorch를 내려받습니다. 설치 파일은 코드 서명 없이 배포합니다. [GitHub에서 설치 파일 받기](https://github.com/LibraLightLuda/SpireLab/releases/latest)

설치 완료 화면과 SpireLab Studio의 **가이드** 메뉴에서 오버레이 사용법과 모델 학습 가이드를 열 수 있습니다. 두 문서는 설치 폴더의 `guides`에 포함되며 인터넷 연결 없이 읽을 수 있습니다.

게임에서 SpireLab을 켜고 재시작하면 Steam에서 게임을 실행할 때마다 로컬 분석기가 자동으로 시작됩니다. 멀티플레이에서는 내 캐릭터와 손패를 기준으로 추천하며 아군 대상은 자리 번호로 구분합니다. F8로 추천을 숨기거나 다시 볼 수 있습니다. 분석기와 모델이 있는 설치 폴더는 계속 필요합니다.

게임 내 추천 패널은 제목줄을 드래그해 옮기고 오른쪽 화살표로 접거나 펼칠 수 있습니다. 마지막 위치는 게임 창 크기에 맞춰 복원됩니다. 전투에서는 피해, 방어, HP 손실, 행동 선택 확률을 색으로 구분합니다.

SpireLab만 켜면 **일반 세이브 · 원본**을 사용합니다. 이 상태에서 게임의 런 포기와 프로필 삭제는 일반 세이브에 반영됩니다. 다른 모드와 함께 사용하면 게임의 모드 세이브 경로를 적용합니다.

## 소스에서 빌드

Windows에서 Git, Python 3.13, .NET SDK와 위 Steam 게임 버전을 준비한 뒤 PowerShell에서 아래 명령을 실행하세요. CPU 환경에서는 첫 명령에 `-Cpu`를 추가하세요.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Setup
```

게임 설치 경로를 직접 지정하려면 첫 명령에 `-Game`과 경로를 추가하세요. 게임 실행 파일과 리소스는 본인이 설치한 게임에서 읽습니다. AlphaDefect의 MIT 라이선스와 별도 자료 범위는 [서드파티 고지](third-party/AlphaDefect/NOTICE.md)에서 확인할 수 있습니다. SpireLab은 Mega Crit의 공식 도구가 아닙니다.

[한국어 사용 설명서](README_KO.md) · [검증 기록](VERIFICATION.md) · [기술 및 출처](RESEARCH.md)
