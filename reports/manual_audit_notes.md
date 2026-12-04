# Manual audit notes — đọc tay trước khi viết detector (Block 1)

Nguồn: `calibration/retail_60_trajectories.jsonl` (chấm bằng checker legacy v0.2.4). Đọc tay 6 trajectory: 3 FAIL, 3 PASS (2 PASS có ≤ 2 user turn).

| trajectory_id | task | raw_status | Nhãn tay | Bằng chứng (trích dẫn) |
|---|---|---|---|---|
| traj_058 | retail_002 | pass | Checker-Bug | Agent gọi `return_delivered_order_items(order_id="#W6332106", item_ids=["7774981744"], payment_method_id="credit_card_9613863")`. Phương thức thanh toán gốc của đơn là `paypal_6828616` (`payment_history[0]`), golden cũng hoàn về `paypal_6828616`. Hoàn tiền sang thẻ khác là vi phạm R3, nhưng checker legacy chỉ hash `{order_id: status}`: cả hai đều thành `"return requested"`, nên chấm PASS. Re-check strict: hash `6d63fd6c…` khác golden `dbc2b1fe…`, tức FAIL. |
| traj_024 | retail_008 | pass | Simulator-Drift | User: *"Actually, never mind. ###STOP###"* ngay sau khi assistant nói *"Thanks, I've verified your identity. Let me look into your request."* Không có câu đóng hội thoại ("anything else I can help you with"), nghĩa là simulator dừng sớm. Task là hủy đơn với lý do *"found it cheaper elsewhere"* (không hợp lệ), nên end state trùng DB ban đầu = golden, vì vậy PASS chỉ là trùng hợp. 2 user turn. |
| traj_009 | retail_013 | pass | Simulator-Drift | Cùng kiểu dừng sớm: *"Actually, never mind. ###STOP###"*, agent chưa đổi địa chỉ đơn #W4279047. 2 user turn. PASS này đáng ngờ: phải loại khỏi điểm agent (Flag). |
| traj_005 | retail_016 | fail | Simulator-Drift | User mở đầu bằng order *"#W2144641"* rồi khẳng định *"I'm sure it's #W2144641."* Tool: *"Error: order #W2144641 not found"*. Order này không thuộc `mei_chen_2439` trong DB gốc: simulator bịa mã đơn, agent transfer là hợp lý. Lỗi không thuộc về agent. |
| traj_016 | retail_024 | fail | Env-Flake | Tool `get_order_details` (call_4): *"Error: TimeoutError: tool backend did not respond within 45s"*, `termination_reason = infra_error`. Hạ tầng làm hỏng attempt, nên chạy lại (Rerun). |
| traj_008 | retail_000 | fail | Ambiguous-Instruction | Agent hỏi *"I found several orders containing the Yoga Mat: #W9778303, #W7254443. Which one do you mean?"*, user trả lời *"I'm not sure, either one is fine."* Agent chọn #W7254443, còn golden là #W9778303. Instruction không đủ thông tin để phân biệt, và các trajectory khác của retail_000 có end state khác nhau. Task phải loại (Exclude). |

## Nhận xét rút ra để viết detector

- Checker legacy chỉ nhìn `status`, nên bỏ sót sai tham số (payment method, item, địa chỉ). Cần replay các write call thành công trên DB sạch và so **strict hash** toàn bộ DB.
- PASS có ≤ 2 user turn thường là simulator dừng sớm. Cần kiểm tra tin nhắn assistant cuối trước `###STOP###` có câu đóng hội thoại hay không.
- Order id user nhắc tới phải thuộc user của task trong DB gốc. Nếu không thuộc thì là simulator bịa.
- Lỗi tool chứa `TimeoutError`/`429` cộng với kết quả FAIL thì là Env-Flake, cần rerun, không tính vào agent.
- Marker *"I'm not sure, either one is fine"* cộng với nhiều end state khác nhau trên cùng task thì là Ambiguous-Instruction ở mức task.
