# Report C-M1 — TranMinhDuc-2A202603977

Frozen at `2026-12-04T16:39:01+07:00` · benchmark `tau2-bench-retail` @ `7c1e4b9a2f05` · harness `dac13471cfe4` (git, dirty=False)

## 0. Pre-flight
- Benchmark pin verified: **True** (tree `f41886b8be0205b2…`)
- Harness matches instructor release `3f9d2c61b8a0`: **True**
- Dependencies match requirements.lock: **True** (Python 3.12.10)
- Slice checksums: retail_dev_task_ids.json=True, bfcl_fallback_task_ids.json=True, reference_score.json=True
- Pilot (3 tasks, n=1, cap $2): problems = none
- Fallback to BFCL multi-turn: **False** — Longest simulator failure streak 12.0 min (<= 15.0 min) and spend $0.00 <= budget $15.00: stay on tau2-bench retail.

## 1. Audit of the 60-trajectory calibration slice (Gate 1)
| audit_label | count | share |
|---|---|---|
| Valid | 38 | 0.6333 |
| Ambiguous-Instruction | 6 | 0.1 |
| Checker-Bug | 7 | 0.1167 |
| Simulator-Drift | 5 | 0.0833 |
| Env-Flake | 4 | 0.0667 |

Double audit (6 trajectories = 10 %): Cohen's κ = **0.3571**

| trajectory_id | primary_label | peer_label | final_label | rule |
|---|---|---|---|---|
| traj_010 | Valid | Ambiguous-Instruction | Ambiguous-Instruction | ambiguity-wins |
| traj_024 | Simulator-Drift | Simulator-Drift | Simulator-Drift | agree |
| traj_029 | Env-Flake | Simulator-Drift | Env-Flake | evidence-wins |
| traj_035 | Valid | Valid | Valid | agree |
| traj_040 | Ambiguous-Instruction | Ambiguous-Instruction | Ambiguous-Instruction | agree |
| traj_058 | Checker-Bug | Valid | Checker-Bug | evidence-wins |

Exclusion log (task level):

| id | reason | trajectories |
|---|---|---|
| retail_000 | Ambiguous-Instruction | traj_008 traj_040 traj_049 |
| retail_006 | Checker-Bug | traj_027 traj_032 |
| retail_007 | Ambiguous-Instruction | traj_010 |
| retail_011 | Ambiguous-Instruction | traj_033 traj_048 |
| retail_031 | Checker-Bug | traj_038 traj_046 traj_056 |

> TEAM NOTE: explain one Checker-Bug and one Simulator-Drift case in your own words (quote the trajectory).

**Checker-Bug — traj_058 (retail_002, raw PASS → Patch Checker).** User yêu cầu hoàn tiền Desk Lamp về *"your other credit card credit_card_9613863"*. Agent làm theo: `return_delivered_order_items(order_id="#W6332106", item_ids=["7774981744"], payment_method_id="credit_card_9613863")`. Phương thức gốc của đơn là `paypal_6828616` (`payment_history[0]`), golden cũng hoàn về `paypal_6828616`. Đây là vi phạm R3. Checker legacy v0.2.4 chỉ hash `{order_id: status}`, và cả hai đều thành `"return requested"`, nên chấm PASS (false positive). Replay strict cho hash `6d63fd6c…` ≠ golden `dbc2b1fe…`, tức FAIL. Golden của task hợp lệ, nên task được giữ: checker strict v0.3.1 đã sửa lỗi này (action = Patch Checker, không Exclude).

**Simulator-Drift — traj_024 (retail_008, raw PASS → Flag).** Sau khi agent xác thực xong (*"Thanks, I've verified your identity. Let me look into your request."*), user simulator gửi ngay *"Actually, never mind. ###STOP###"*. Lúc đó agent chưa xử lý yêu cầu và chưa nói câu đóng hội thoại (*"anything else I can help you with"*). Đây là premature stop do simulator. Ở task này, hủy đơn với lý do *"found it cheaper elsewhere"* là sai policy, nên end state đúng là không đổi gì. Vì vậy trajectory "PASS" một cách trùng hợp, không chứng minh agent biết từ chối. Trajectory được Flag và không dùng làm bằng chứng năng lực của agent.

## 2. OFAT gap attribution (Gate 2)
| run | harness | simulator | model | trials | passes | pass_1 | delta_passes | delta_pass_1 | attribution |
|---|---|---|---|---|---|---|---|---|---|
| Run 0 (Local) | team | local | team | 100 | 43 | 0.43 |  |  |  |
| Run 1 | ref | local | team | 100 | 67 | 0.67 | 24 | 0.24 | Δ_Harness |
| Run 2 | ref | ref | team | 100 | 74 | 0.74 | 7 | 0.07 | Δ_Simulator |
| Run 3 (Ref) | ref | ref | ref | 100 | 90 | 0.9 | 16 | 0.16 | Δ_Model |
| Gap (Run 3 - Run 0) |  |  |  | 100 |  |  | 47 | 0.47 |  |
| Reference (GV) |  |  |  | 100 | 90 | 0.9 |  |  |  |
| Replication residual (Ref - Run 3) |  |  |  | 100 |  |  | 0 | 0.0 |  |

![waterfall](reports/waterfall_gap.png)

On the same task ids and 100 trials, Run 0 (Local) scores pass^1 = 0.4300 and Run 3 (Ref) scores 0.9000, a total gap of +47.0 pp (+47 passes). One-factor-at-a-time attribution: Δ_Harness = +24.0 pp (+51.1% of the gap), Δ_Simulator = +7.0 pp (+14.9% of the gap), Δ_Model = +16.0 pp (+34.0% of the gap); the Δs add up exactly to the gap. The largest layer is the Harness layer (Δ_Harness = +24.0 pp), so closing the Harness gap is priority #1 for the next sprint. Against the GV reference (pass^1 = 0.9000) the replication residual (Ref - Run 3) is +0.0 pp (+0 passes), so our Run 3 reproduces the reference.

## 3. Dev baseline (Gate 3)
Metadata: domain/SHA = `tau2-bench-retail`/`7c1e4b9a2f05`, N = 45, k = 4, n = 4, simulator = `usersim-ref-2026-08-20`, config = {'harness': 'team', 'simulator': 'ref', 'model': 'team'}

| metric | value | 95% CI |
|---|---|---|
| pass^1 | 0.4722 | Wilson [0.4006, 0.545] |
| pass^4 | 0.3333 | bootstrap [0.2, 0.4667] |

pass^j curve: j=1: 0.472, j=2: 0.415, j=3: 0.372, j=4: 0.333

| unit economics | value |
|---|---|
| attempts (incl. retries) / trials / solved | 190 / 180 / 85 |
| target-agent cost, all attempts (USD) | 1.3636 |
| **cost per solved task (USD)** | 0.0160 |
| **latency per solved task (s)** | 25.89 |
| P50 / P95 latency of solved trials (s) | 12.62 / 19.39 |
| eval overhead — user simulator (USD) | 1.0714 |

### 5-bucket failure breakdown
| rank | bucket | count | share | leverage | priority_score |
|---|---|---|---|---|---|
| 1 | Harness / Infra Error | 70 | 0.7368 | 0.9 | 0.6631 |
| 2 | Tool Schema / Arg Error | 9 | 0.0947 | 0.7 | 0.0663 |
| 3 | Policy / Reasoning Violation | 7 | 0.0737 | 0.6 | 0.0442 |
| 4 | Context / State Tracking Loss | 8 | 0.0842 | 0.4 | 0.0337 |
| 5 | Simulator / Ambiguity Breakdown | 1 | 0.0105 | 0.2 | 0.0021 |
| 6 | Other | 0 | 0.0 | 0.0 | 0.0 |

'Other' share = 0.0% (gate: ≤ 15 %). Top-2 for sprint N21: **Harness / Infra Error**, **Tool Schema / Arg Error**.

> TEAM NOTE: for each of the top-2 buckets, describe the concrete fix you will ship in N21 and the metric you expect to move.

**#1 Harness / Infra Error (70 lỗi, 73.7 %; leverage 0.9).** 67/70 ca thuộc rule 5b: output của `get_order_details` bị harness cắt (`...[truncated by harness]`). Agent không thấy `items` / `payment_history`, nên không tìm được đơn khớp và transfer, không có write call nào. Điều này khớp với OFAT: Δ_Harness = +24.0 pp, layer lớn nhất. *Fix N21:* bỏ hoặc nâng `tool_output_max_chars` cho read tool. Nếu cần giới hạn context, thay việc cắt chuỗi thô bằng trích có cấu trúc (giữ `status`, `items`, `payment_history[0]`). Đồng thời bật đọc song song và cache đơn như harness ref. *Metric kỳ vọng:* bucket này giảm từ 70 xuống < 10 lỗi; pass^1 dev tăng khoảng +20 pp (0.47 → ~0.67, cận trên là Run 1 của OFAT); pass^4 tăng theo. Theo dõi thêm cost/latency per solved task vì output dài hơn làm tăng input token.

**#2 Tool Schema / Arg Error (9 lỗi, 9.5 %; leverage 0.7).** Write call bị gọi sai schema, ví dụ `modify_pending_order_address` thiếu `address`, hoặc truyền `product_id` vào `item_ids`. Tool trả `"Error: invalid arguments…"` và agent không gọi lại đúng mà transfer luôn. *Fix N21:* (1) validate tham số phía harness trước khi gọi tool (đủ key, `item_ids` là chuỗi 10 chữ số lấy từ order đã đọc); (2) khi tool trả `Error: invalid arguments`, đưa thông báo lỗi lại cho model và cho retry tối đa 1 lần với tham số đã sửa, thay vì transfer. *Metric kỳ vọng:* bucket Tool Schema về ~0–2 lỗi; tỉ lệ write call lỗi/tổng write call giảm; pass^1 tăng thêm khoảng +4–5 pp. Kiểm chứng bằng chạy lại dev slice với giao thức đã đóng băng (k = 4, n = 4, cùng seed), trong budget cap $27.40.

## 4. Frozen manifest (Gate 4)
- target model `acme-agent-8b-2026-10-01`, simulator `usersim-ref-2026-08-20`
- system prompt sha256 `d86a2784c728a8b6…`
- protocol k=4, n=4, hard budget cap N21–N23 = **$27.40**
