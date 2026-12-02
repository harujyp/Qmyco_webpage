Q-myco Version Toolkit 1.0
별도 폴더에 압축 해제하고 Start_Version_Manager.bat 실행 (Python/Tkinter 필요).
홈페이지 검사: 첨부 v0.8의 35개 파일과 해시 비교. website-content.js는 사용자 데이터이므로 제외. 수정된 사진도 차이로 표시될 수 있으며 오류라는 뜻은 아님.
연구용 도감 검사: v0.9.2 badge 패치의 index.html/app.js/style.css 또는 새 index.html을 비교. 다른 파일 전체 버전은 판정하지 않음.
업데이트: 서버 종료 후 v0.9.2 badge의 세 파일이 정확히 일치할 때 index.html만 자동 백업하고 교체. 불일치하면 중단. 다른 버전을 강제 덮어쓰지 않음.
복원: 서버 종료 후 _version_backups/시간/index.html을 도감 폴더로 복사. 기존 데이터는 변경하지 않음.
권장 보관 구조: Website/ , Research_Atlas/ , Releases/ , Backups/ , Public_Atlas_Exports/ 각각 분리. 패치 ZIP과 release-manifest.json을 Releases에 보관. website-content.js, atlas-link.json, qmyco-user-settings.json, data.json/data.js, images, 원본 Excel 및 사진은 별도 백업. Public Atlas 승인 목록은 비공개로 보관.
홈페이지 코드와 연구용 도감 코드는 독립 버전. 홈페이지 v0.8 고정, 연구용 v0.9.4는 화면 버전만 변경. 통합 관리자 v0.8 및 공개용 템플릿은 유지. 버전 관리자 자체는 별도 1.0.
