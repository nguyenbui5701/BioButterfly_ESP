# BioButterfly_ESP — Solution Architecture Design

**Trạng thái / Status:** DESIGN_DRAFT — chờ Product Owner duyệt. **Rules-first baseline update:** 2026-11-23, owner đã chọn gamepad ESP-NOW làm đường điều khiển chính.  
**Người phụ trách / Owner:** Solution Architect (SA).  
**Khởi tạo / Date:** 2026-11-23.

## Mục tiêu

Thiết kế bướm robot sử dụng **ESP32 gamepad (TX) -> ESP-NOW -> XIAO ESP32-C3 (RX)** điều khiển hai cánh bằng SDS1601, hệ thống bảo vệ khi mất kết nối và giao diện web tùy chọn sau cho cấu hình/chẩn đoán và quy trình kiểm thử phần cứng an toàn. Ưu tiên thiết kế có thể kiểm chứng từng bước thay vì sao chép toàn bộ dự án tham khảo.

**Chỉ giao task trong phạm vi thiết kế đã được owner duyệt.** TASK-001 đã được duyệt riêng; full product Design vẫn DRAFT. Các giả định phần cứng vẫn phải kiểm chứng trên thiết bị thực tế.

## Bộ tài liệu thiết kế

| File | Nội dung |
| --- | --- |
| [01_REQUIREMENTS.md](01_REQUIREMENTS.md) | Product requirements, MVP, acceptance, NFR |
| [02_UI_UX.md](02_UI_UX.md) | Mobile pilot cockpit, calibration UI, protocol examples |
| [03_SYSTEM_ARCHITECTURE.md](03_SYSTEM_ARCHITECTURE.md) | Firmware components, safety supervisor, state machine |
| [04_HARDWARE_AND_SAFETY.md](04_HARDWARE_AND_SAFETY.md) | Hardware layout, LiPo/servo safety, bench test gates |
| [05_AI_WORK_RULES.md](05_AI_WORK_RULES.md) | SA and AI Code roles, branch/commit rules, PR workflow |
| [06_DECISIONS_AND_ROADMAP.md](06_DECISIONS_AND_ROADMAP.md) | ADRs, roadmap, review ledger, design approval gates |
| [07_REFERENCE_AUDIT.md](07_REFERENCE_AUDIT.md) | Findings from original firmware and Google Drive research |
| **[AGENTS.md](AGENTS.md)** | **Điểm bắt đầu bắt buộc cho mọi AI: role, thứ tự đọc, reporting** |
| [08_MULTI_AGENT_RULES.md](08_MULTI_AGENT_RULES.md) | Quy tắc phối hợp SA, AI-3D, AI-HW và AI-SW; interface và handoff |
| [09_SENIOR_3D_AGENT.md](09_SENIOR_3D_AGENT.md) | Senior AI thiết kế cơ khí, cánh, CAD và in 3D |
| [10_SENIOR_HARDWARE_AGENT.md](10_SENIOR_HARDWARE_AGENT.md) | Senior AI điện tử, nguồn, mạch, PCB và safety |
| [11_SENIOR_SOFTWARE_AGENT.md](11_SENIOR_SOFTWARE_AGENT.md) | Senior AI firmware ESP32, UI, điều khiển và tests |
| **[12_AS_BUILT_INPUTS_AND_BLOCKERS.md](12_AS_BUILT_INPUTS_AND_BLOCKERS.md)** | **Baseline thực tế, hash STL/Gerber, những kết quả đã xác minh và blocker** |
| [13_ESP_NOW_DUAL_FIRMWARE_RULES.md](13_ESP_NOW_DUAL_FIRMWARE_RULES.md) | Rules ESP-NOW, gamepad TX/bướm RX, STOP, pairing, mất sóng |
| [14_ARMV5_HORN_AND_CARBON_FIT_RULES.md](14_ARMV5_HORN_AND_CARBON_FIT_RULES.md) | Rules sửa ARMV5, horn nhựa in 3D, 2 ốc và lỗ carbon 1.5mm |
| [15_PCB_V11_ASSEMBLY_AND_POWER_RULES.md](15_PCB_V11_ASSEMBLY_AND_POWER_RULES.md) | Rules kiểm tra Gerber PCB 4 lớp, linh kiện, pin/sạc và an toàn nguồn |
| **[16_HORN_3HOLE_2BOLT_PRETASK_PLAN.md](16_HORN_3HOLE_2BOLT_PRETASK_PLAN.md)** | **Owner đã chốt horn in hoàn toàn nhựa, gắn trực tiếp spline SDS1601; 3 lỗ thẳng hàng, 2 lỗ ARM, 2 ốc M1.6 dự kiến** |
| **[17_BAMBU_A1_25T_SPLINE_PRINT_VALIDATION.md](17_BAMBU_A1_25T_SPLINE_PRINT_VALIDATION.md)** | **25T Ø4,9mm + Bambu Lab A1: kiểm tra nozzle/material, in spline coupon và gate độ bền trước khi in horn thật** |
| **[18_OPENSCAD_CUSTOMIZER_25T_REVIEW.md](18_OPENSCAD_CUSTOMIZER_25T_REVIEW.md)** | **Đã chốt P7: 3 lỗ horn thẳng hàng cách 3,5mm, 2 lỗ ngoài cách 7mm; preset Futaba 3F Ø5,92 không phù hợp SDS1601 Ø4,9** |
| **[19_HORN_EXISTING_SPLINE_INTERFACE.md](19_HORN_EXISTING_SPLINE_INTERFACE.md)** | **Owner đã có phần spline cơ khí; tiếp tục thiết kế horn nhựa, phân biệt trục servo có răng với đầu nối spline rời để chọn lỗ tâm chính xác** |

| [20_ESPNOW_LINK_SMOKE_PRETASK_PLAN.md](20_ESPNOW_LINK_SMOKE_PRETASK_PLAN.md) | **Plan TASK-001: test ESP-NOW 2 chiều giữa gamepad ESP32 và XIAO ESP32-C3 độc lập, chưa nối servo/PCB/pin 2S** |

## Đội ngũ AI chuyên trách

- **SA (tôi):** điều phối thiết kế liên ngành, quản lý rules, tạo Task sau phê duyệt, review và comment PR.
- **AI-3D:** thiết kế cơ cấu cánh/vỏ/frame, dựng CAD, đánh giá khối lượng và dung sai in.
- **AI-HW:** định nghĩa sơ đồ mạch, nguồn, pin/sạc/bảo vệ, giao diện servo và điện tử.
- **AI-SW:** phát triển ESP32 firmware, local web UI, state-machine và kiểm thử.

Mỗi AI phải bắt đầu bằng **[Design/AGENTS.md](AGENTS.md)**, sau đó đọc rules chung, role-specific rules và **file 12–18 liên quan trước khi thay đổi thiết kế**. Chúng là các **vai trò để giao cho những AI agent**; hiện không có ba phiên AI độc lập tự động chạy. Mọi AI chuyên môn chỉ triển khai sau khi được SA giao Task theo design đã duyệt. Không sửa chéo artifact của nhau.

## Quy trình làm việc

1. SA đọc nguồn tham khảo và chỉ cập nhật Design/ trong giai đoạn design. Mỗi thay đổi cần commit trên GitHub.
2. Product Owner duyệt phạm vi MVP, architecture, UI, phần cứng và quy tắc làm việc. SA ghi lại phiên bản thiết kế được duyệt bằng commit SHA.
3. **Chỉ sau khi design được duyệt**, SA tạo file Task/TASK-NNN-*.md quy định AI Code phải đọc gì, sửa file nào, tiêu chí nào và các bằng chứng test cần nộp.
4. AI-3D, AI-HW hoặc AI-SW được giao task riêng, làm việc trên nhánh riêng và mở PR. SA đọc Task + Design và review độc lập trong ReviewPR/PR-N, không thay đổi working tree của AI Code.
5. SA post comment review lên PR. Nếu có BLOCKER/MAJOR: giữ checkout + task, bổ sung điểm cần sửa. Nếu không có blocker: review có thể APPROVE; dọn riêng checkout và xóa file task được giao (sau khi lưu vết PR + quyết định trong design ledger), theo 05_AI_WORK_RULES.md.
6. Product Owner quyết định merge. Không suy luận có thể bay chỉ từ kết quả build phần mềm.

## Đã xác minh từ file bạn vừa cung cấp

- **Có thật theo chủ sở hữu:** XIAO ESP32-C3, gamepad ESP32, SDS1601, hai pin 3.7V 220mAh, PCB Gerber V1.1, ARMV5 đã in và FC Mount V5 chưa in.
- **Có thật theo dữ liệu file:** ARMV5 STL chứa 2 chi tiết lưới kín, FC Mount V5 chứa 1; Gerber có 4 lớp đồng, outline khoảng 18.5 x 45mm. Dữ liệu 3D/PCB chưa chứng minh fit hoặc an toàn cấp nguồn.
- **Owner đã chốt concept horn:** in nhựa 3D nguyên horn, trực tiếp lắp trục SDS1601, 3 lỗ thẳng hàng trên horn, 2 lỗ khung cánh tương ứng để gắn 2 ốc, lỗ giữa dự phòng. **Owner đã xác nhận spline 25T/Ø4,9mm và máy Bambu Lab A1**; vẫn phải đo biên dạng răng và in coupon kiểm tra, **không** dùng lỗ tròn SG90 thay spline. Cần biết nozzle đang lắp và vật liệu. 3 trong 4 lỗ carbon của ARM in vẫn chưa vừa; PCB chưa xác nhận BOM/schematic/nguồn.
- **Điều khiển M0:** gamepad ESP-NOW là kế hoạch chủ sở hữu; UI WebSocket trên điện thoại trong design cũ hiện được xem như ý tưởng cũ, KHÔNG là nguồn điều khiển chính.
- **File nguồn gốc** (STL/Gerber) chỉ được đính kèm ở cuộc trò chuyện, **chưa có trong repository**; các AI cần xin lại file/hashes, không đoán đường dẫn.

**Tình trạng:** TASK_001_FUNCTIONAL_LINK_TEST_PASS / SA_APPROVED_WITH_DOCUMENTARY_EXCEPTIONS / MERGED / TASK_002_GAMEPAD_INPUT_MVP_FUNCTIONAL_PASS / STRICT_S17_STOP_RETAINED / OWNER_MERGED.

## Lưu ý quan trọng về ảnh tùy chỉnh horn mới

Mã [mezger/customizable-servo-arm](https://github.com/mezger/customizable-servo-arm) được kiểm tra trực tiếp: preset Futaba 3F **25T Ø5,92mm**, khác spline SDS1601 **25T Ø4,90mm** (owner đã xác nhận). Preset SG90 trong cùng mã là **21T Ø4,90mm**, cũng không phù hợp. **Phải tạo spline SDS1601 tùy chỉnh** sau khi đo biên dạng và in coupon; không dùng ngay preset từ ảnh.

Thông số **Arm hole distance=6mm** trong ảnh là khoảng cách **hai lỗ liên tiếp**, nên giữa hai lỗ ngoài (dùng 2 ốc) là **12mm**; không giống proposal cũ **7mm**. **Owner đã chọn phương án B/P7 (ngày 2026-11-24)**: khoảng cách hai lỗ kế tiếp **3,5mm**, hai lỗ ngoài dùng để bắt **2 ốc** cách nhau **7mm**. ARMV5 có **2 lỗ trùng H1/H3**. P12 từ ảnh không được chọn. Vẫn cần xác minh vị trí H1 so với hub, độ dày và dung sai khi in trên Bambu A1. Chi tiết Design/18. Chưa sản xuất STL.

## Nguồn tham khảo

- [ESP-FLUTTER firmware by Max Imagination](https://github.com/maximagination1/ESP-FLUTTER) — README nêu giấy phép **PolyForm Noncommercial 1.0.0**. Quyền sử dụng thương mại/nhập lại source và asset phải xét riêng.
- [Google Drive: ESP-FLUTTER project files](https://drive.google.com/drive/folders/1XTTW8Ez_hmZl5E6mPUDXgX2qnnI3Cp2e).

Google Drive tham khảo **đã truy cập và kiểm tra được** các nhóm Datasheets, Wiring Diagrams, Wing Files, App Screenshots, PCB Files và danh mục tài liệu khác. Đã xem hình datasheet servo SDS1601, sơ đồ đấu nối modular, schematic PCB, bản vẽ hai cánh và bảng độ dài thanh carbon. Tuy nhiên, **chưa xác minh bất kỳ mạch và thông số phần cứng nào trên bản build thực tế của chúng ta**, chưa kiểm tra chi tiết Gerber/PCB assembly, chưa xác nhận đo dòng servo hay an toàn bộ sạc.

**Điểm kỹ thuật cần xác minh:** tài liệu wiring, PCB schematic và firmware tham khảo có những giá trị chia áp đo pin khác nhau; phạm vi PWM tham khảo cũng rộng hơn dải xung quảng cáo trong datasheet SDS1601. Không được dùng trực tiếp các thông số này mà không kiểm tra.

## Current gate

**FULL_DESIGN_DRAFT / TASK_001_FUNCTIONAL_LINK_TEST_PASS.** SA nghiệm thu PR #1 tại HEAD e34c3251de7e45336852992477ec2b0c72cf5015 với ngoại lệ hồ sơ; [Final Review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/1#issuecomment-7315310481). File giao việc đã đóng, [lịch sử Task](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/3f7d272bf048307fe454d0d26fffb9a50830539f/Task/TASK-001-espnow-link-smoke.md) được giữ. Owner đã merge tại [694ce52](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/694ce52ce25e6220335782e3ba4680f6110941ae). Không nạp lại firmware hoặc chạy lại test TASK-001; TASK-002 đã được duyệt riêng theo ADR-020. Xem giới hạn nghiệm thu tại [06_DECISIONS_AND_ROADMAP.md](06_DECISIONS_AND_ROADMAP.md).

**TASK-002:** [21_GAMEPAD_INPUT_MVP_PRETASK_PLAN.md](21_GAMEPAD_INPUT_MVP_PRETASK_PLAN.md) — scoped design accepted on USB-only diagnostic bench, 31/31 physical actions and 281/281 exact normal packets; [final SA review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/2#issuecomment-7352315480), [historical assignment](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/92b8c398338d67c595975d5ae302ad17f371698a/Task/TASK-002-gamepad-input-mvp.md). Two strict S17 exceptions retained; no unqualified runner PASS. Temporary Task retired; Owner merge verified at 9765785eaa599376c246419125759331b39e79da (reviewed HEAD 2bd1f0fc7e2658c5d6ad98819761f6b9d1d78576). No remaining flash authority or hardware rerun; TASK-003 host-only scope accepted below; Owner merge verified at 7c532332ed9e26594aece31950607a3e65cfc872.

## TASK-003 next design gate

[TASK-003 pretask proposal](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/98f8840fc41dee1d3e430c635d41bbb326bbc742/Design/22_FLIGHT_COMMAND_SAFETY_PRETASK_PLAN.md) — **SA_APPROVED / FC_HOST_LOGIC_PASS / C0–C3_ACCEPTED / OWNER_MERGED**. Owner approved immutable Design/22 at 98f8840fc41dee1d3e430c635d41bbb326bbc742; [approval record](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/b63cfdfbdb171278f34476f41c062929e82916b0). [Historical assignment](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/15923db00d69ff82ecdcfd698053eb7e9a1ef719/Task/TASK-003-flight-command-safety.md) retired after [SA final review](https://github.com/nguyenbui5701/BioButterfly_ESP/pull/3#issuecomment-7368795696) at exact HEAD 1e4f251a744a8e8f7df1d01c00e24fd38ee8a5b2. Independent focused host verification 13/13 scenarios,1782 assertions PASS; full C0–C3 campaign accepted from submitted evidence, not rerun. TASK-003 assignment retired; Owner merge verified at 7c532332ed9e26594aece31950607a3e65cfc872. TASK-004 separately approved for I0/I1 below; physical integration held. Virtual outputs only, no target build/flash/servo. TASK-001/002 frozen; no hardware rerun or previous write authority. Full product remains DRAFT.

## TASK-004 next design gate

[Design/23 — TX/RX Virtual Bench](https://github.com/nguyenbui5701/BioButterfly_ESP/blob/cbc4815f7788dc5be244b7375ec954ba7d53602c/Design/23_TX_RX_VIRTUAL_BENCH_PRETASK_PLAN.md) — **SCOPED_DESIGN_APPROVED / TASK_READY / I0_I1_GO / I2_I3_HELD**. Owner approved exact Design/23 cbc4815f7788dc5be244b7375ec954ba7d53602c; [approval record](https://github.com/nguyenbui5701/BioButterfly_ESP/commit/5a4b6dc24a3aa350dea622e14a68eb2c3e4fd8e1). Active [TASK-004](../Task/TASK-004-tx-rx-virtual-bench.md), AI-SW only, one draft PR, I0 host integration and I1 dual target build/manifest. TASK001–003 frozen. I2 exact artifact review and separate new Owner GO mandatory before I3 hardware; zero available flash receipts, no current write/COM/reset authority. Virtual outputs only, no actuator/PCB/2S/flight. Full product remains DRAFT.
