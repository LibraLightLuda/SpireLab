# 오픈소스 검토 · 2026-12-12

## 채택과 제외 근거

[AlphaDefect 논문](https://arxiv.org/abs/2611.31076)과 [저장소](https://github.com/hmty-CHEN/AlphaDefect-Public)의 51b6ccba61d181740a040be0d76874a8f72ad544를 사용합니다. 저자의 MIT 범위에는 코드와 가중치가 포함됩니다. 게임 자산, 콘텐츠 카탈로그 및 타사 통계는 [NOTICE](https://github.com/hmty-CHEN/AlphaDefect-Public/blob/main/NOTICE.md) 예외를 확인하세요. 배포본은 사용자의 설치본과 upstream을 설치 단계에서 연결합니다. 게임 파일 재배포나 워크숍 등록을 하지 않았습니다.

- v0.111.0 엔진과 관측 형식 19, 20, 23용 디펙트, 리젠트, 사일런트 가중치를 설치본 v0.111.1에서 사용했습니다. 두 버전은 완전한 동등성이 확인되지 않았습니다. 원 저자의 생방송 모드는 공개되지 않아 별도 어댑터를 작성했습니다.
- 아이언클래드와 네크로바인더는 v0.113.1의 형식 28 네트워크가 구형 형식 22를 받습니다. 어휘 앞 2,287개가 일치하며 실제 전진 계산과 짧은 플레이를 확인했습니다. 특성 차이가 남습니다. 폴은 가중치를 검증한 뒤 활성 목록에서 제외했습니다.
- [SpireNet 논문](https://arxiv.org/abs/2612.14299)과 [v2.2](https://github.com/YuuLuo/spirenet/releases/tag/v2.2)의 6종 PT와 체크섬을 확인했습니다. 게임 v0.114.0용 호스트와 [SpireAdvisor](https://github.com/YuuLuo/spire-advisor) v0.115.0의 소스를 받아 설치본으로 컴파일을 시도했습니다. Dread, Dominion, 변경된 RunManager와 예측 API 등이 맞지 않아 배포 경로에서 제외했습니다. 해당 소스는 로컬 vendor/net, vendor/advisor에 조사용으로만 남습니다.
- [Mega Crit 모드 규칙](https://megacrit.com/sts2-mod-rules/)은 Steam Workshop 심사 범위입니다. 로컬 파일을 쓰는 이 모드의 워크숍 통과 여부나 공식 승인은 확인되지 않았습니다.
- [Spire Codex API](https://spire-codex.com/developers), [OP.GG](https://op.gg/ko/slay-the-spire2/), [Untapped](https://sts2.untapped.gg/), [Deck Compass](https://www.nexusmods.com/slaythespire2/mods/627)는 공개 통계나 UX 참고 후보로만 남겼습니다. 접근 가능 범위, 데이터 재배포 권리와 설치 버전별 보정이 불명확하여 별도 수집이나 승률 표시에 쓰지 않았습니다.

## 후보별 조사 기록

GitHub API의 push 일자와 조회 당시 최근 릴리스, 라이선스 표기를 기록했습니다. 미확인 표시는 권한 허용이나 저장소 부재를 뜻하지 않습니다. 후보 전부의 소스와 바이너리를 실행 검증하지는 않았습니다.

| 프로젝트 | 최근 push | 최근 릴리스 | 라이선스 | 판단 |
|---|---|---|---|---|
| [hmty-CHEN/AlphaDefect-Public](https://github.com/hmty-CHEN/AlphaDefect-Public) | 2026-11-28 | weights-v7 | MIT | 헤드리스, 관측, 모델 채택 |
| [thecaous1-hash/arcana-codex](https://github.com/thecaous1-hash/arcana-codex) | 2026-09-09 | 미확인 | NOASSERTION | 한국어 UI 후보, 권리 미확인 |
| [Alchyr/BaseLib-StS2](https://github.com/Alchyr/BaseLib-StS2) | 2026-12-07 | v3.4.9 | MIT | 콘텐츠 추가 기능 불필요 |
| [Torch1230/CombatSolver](https://github.com/Torch1230/CombatSolver) | 2026-12-11 | v1.1.1 | MIT | 전투 특화, 추후 정합성 비교 후보 |
| [favet/divine-sts2](https://github.com/favet/divine-sts2) | 2026-09-03 | 미확인 | MIT | 헤드리스 기능 중복 |
| [Alchyr/ModTemplate-StS2](https://github.com/Alchyr/ModTemplate-StS2) | 2026-10-30 | 미확인 | 미확인 | 직접 SDK 참조로 대체 |
| [YuuLuo/spire-advisor](https://github.com/YuuLuo/spire-advisor) | 2026-12-11 | v1.9.0 | MIT | 화면 탐지 구조 참고, 배포 제외 |
| [ptrlrd/spire-codex](https://github.com/ptrlrd/spire-codex) | 2026-12-11 | v1.1.3 | NOASSERTION | API 권리 별도 검토 필요 |
| [tfriedel/spire-mentor](https://github.com/tfriedel/spire-mentor) | 2026-12-02 | weights-2026-12-02 | MIT | 독립 전투 시뮬레이터 계통 |
| [shinnku-nikaidou/spire-zero](https://github.com/shinnku-nikaidou/spire-zero) | 2026-12-05 | mod-1.1.1 | MIT | 별도 호스트와 학습 통합 필요 |
| [YuuLuo/spirenet](https://github.com/YuuLuo/spirenet) | 2026-12-04 | v2.2 | MIT | 가중치 확보, 버전 불일치 |
| [Wuxie233/SpireVibePlaying](https://github.com/Wuxie233/SpireVibePlaying) | 2026-03-22 | 미확인 | 미확인 | 모델 배포와 라이선스 미확인 |
| [ebadon16/sts2-advisor](https://github.com/ebadon16/sts2-advisor) | 2026-09-30 | 미확인 | 미확인 | 커뮤니티 지표 중심 |
| [ing-gom/sts2-card-advisor](https://github.com/ing-gom/sts2-card-advisor) | 2026-07-15 | v1.16.0 | 미확인 | 카드 대시보드 중심 |
| [ing-gom/sts2-combat-advisor](https://github.com/ing-gom/sts2-combat-advisor) | 2026-08-05 | v0.3.0 | MIT | 전투 화살표 UI 후보 |
| [zhiyue/sts2-rl-agent](https://github.com/zhiyue/sts2-rl-agent) | 2026-10-24 | 미확인 | 미확인 | 코드 재사용 조건 미확인 |
| [yizhang-dream/sts2-simulator](https://github.com/yizhang-dream/sts2-simulator) | 2026-09-23 | 미확인 | 미확인 | 별도 규칙 엔진의 패치 일치 미검증 |
| [HalfVulpes/sts2ai](https://github.com/HalfVulpes/sts2ai) | 2026-11-10 | v1.0 | GPL-2.0 | GPL 및 별도 평가 프로토콜 |
| [Gennadiyev/STS2MCP](https://github.com/Gennadiyev/STS2MCP) | 2026-07-29 | 0.4.0 | MIT | 게임 조작 인터페이스가 불필요 |
