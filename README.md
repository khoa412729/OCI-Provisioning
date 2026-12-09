# OCI Capacity-aware Auto Provisioning — v0.1.0

**Status: PASS_AUTONOMY_MACHINE_PREFLIGHT_LIMITED_SCOPE / PLAN_AND_APPLY_LOCKED.** Latest runtime and 105/105 regression evidence: ACCEPTANCE.md; resume from HANDOFF.md.

Dùng lại Oracle Resource Manager stack `ai-runtime-01-stack` đã tạo và Plan thành công. Không sao chép Terraform, không tạo lại VCN, không đưa OCID, SSH key hay API key thật vào Git. Tài nguyên đích duy nhất: `ai-runtime-01`, Singapore AD-1, A1.Flex 2 OCPU / 12 GB, public IPv4, boot mặc định đã được xem trên Console. `main.tf` trong ZIP đã cung cấp được pin bằng SHA-256; mọi thay đổi phải được review lại trước khi sửa pin. Log Plan ngày 08/12/2026 có `1 to add, 0 to change, 0 to destroy`.

## Maximum Bounded Autonomy

See [OWNER_SETUP.md](OWNER_SETUP.md) for consolidated owner setup. Separate PLAN-only and Apply identities; both inactive. Actual read-only preflight passes; historical structured Plan API remains blocked. No scope expansion.

## Bố cục

- `engine.py`: Capacity Monitor, Retry Controller, Cost Guard, Idempotency Guard, Audit Log, OCI SDK adapter. Một bước điều phối mỗi lần chạy; không sleep chờ capacity.
- `scope_audit.py`, `readiness_audit.py`: read-only live evidence probes; never authorize Apply.
- `bounded_autonomy.py`: live preflight and separately guarded PLAN-only controller; staged workflow and approval template in activation/.
- `history_guard.py`: circuit breaker theo lịch sử workflow trong cửa sổ đã kích hoạt; chỉ đọc Actions API.
- `.github/workflows/ci.yml`: kiểm thử không dùng credentials.
- `.github/workflows/capacity.yml`: cron phút 7 và 37 mỗi giờ, bị vô hiệu ở cấp job cho tới khi `OCI_MONITOR_ENABLED=true`. Chỉ gọi Capacity Report, không gọi CreateJob.
- `activation/provision.yml.disabled`: template chưa được GitHub đăng ký; phải qua gate nghiệm thu riêng trước khi đưa vào `.github/workflows/`.
- `tests/`, `test-results.txt`, `ACCEPTANCE.md`: kiểm thử và giới hạn của nghiệm thu.

## 1. Repository

Private repository riêng `khoa412729/OCI-Provisioning`, branch main. Không push vào Fundamentals. Không commit tệp tải từ Oracle, `.pem`, `.key`, approval thật hoặc log OCI gốc. Bản local v0.1.0: 2ab937b85ff9110421a0b1d6064cf2ce96d5dc12; commit GitHub có lịch sử riêng vì repo được khởi tạo bằng README trên GitHub.

## 2. Kết nối monitor — chưa tạo VPS

Tạo IAM user riêng và group `ai-provisioners` trong Default identity domain. API key tạo bằng user quản trị hiện tại KHÔNG được đưa vào GitHub. Tạo API key mới cho user dịch vụ. Policy theo tài liệu Core Services (cần kiểm tra đúng tên group/domain trong tenancy):

```text
Allow group ai-provisioners to manage compute-capacity-reports in tenancy
```

Quyền `manage` với resource type này bao gồm `COMPUTE_CAPACITY_REPORT_CREATE`; không cấp quyền tạo instance. Không dùng `manage all-resources` hoặc quyền Administrators. Nếu user dịch vụ chưa được tạo, dừng bước xác thực ở đây. Sau khi tạo key riêng, có thể thu hồi key quản trị mới tạo nếu không sử dụng cho công việc khác; đừng thu hồi key đang dùng.

Trong repo private: Settings → Environments → tạo `oci-monitor`. Hạn chế deploy từ main. Thêm environment secrets `OCI_USER`, `OCI_TENANCY`, `OCI_FINGERPRINT`, `OCI_PRIVATE_KEY` (nội dung PEM, không gửi qua chat). Thêm repository variables:

| Variable | Giá trị |
|---|---|
| OCI_AD | Availability domain đầy đủ, gồm prefix tenancy, xem trong Plan |
| OCI_WINDOW_START | UTC ISO-8601, ví dụ `2026-12-09T00:00:00+00:00` (chọn giờ bắt đầu thực tế, không dùng giá trị ví dụ nếu đã qua hạn) |
| OCI_MONITOR_ENABLED | `false` ban đầu |
| OCI_APPLY_ENABLED | `false` |
| OCI_STACK_ID | OCID của stack (Details → Copy; chỉ cần ở giai đoạn provision) |

Chạy CI, xác nhận không có secrets trong code và kiểm tra hạn mức Actions. Bật monitor sau khi IAM đã được xác nhận, rồi chạy workflow thủ công lần đầu. Đọc audit `CAPACITY_RESPONSE` và `AVAILABLE` / `RETRY_NEXT_TICK`. API trả sai shape, trạng thái lạ, lỗi quyền, hoặc lỗi mạng sẽ fail closed và circuit breaker chặn lượt sau. Không cần chạy Apply để kiểm thử quyền monitor. GitHub Actions schedule có thể trễ/bỏ lượt, không bảo đảm đúng từng 30 phút.

## 3. Gate trước khi mở khóa provisioning

**Không copy template vào `.github/workflows` trước khi tất cả các mục dưới đây được kiểm chứng thực tế và có phê duyệt.**

1. Xác nhận SDK đã cài đúng bản pin, Actions CI xanh, monitor real API thành công, không lộ credentials; rà soát dependency chain (transitive dependencies chưa khóa đầy đủ).
2. Tạo user/credential provisioning tách riêng monitor. Kiểm tra tài liệu IAM Resource Manager: cần đọc stack và job (gồm GetStackTfConfig, GetJobTfConfig, GetJobLogsContent), quyền tạo job chỉ cho PLAN/APPLY, đọc instance, đọc region subscription và service limits, cùng quyền tối thiểu để Resource Manager tạo instance dùng subnet/boot volume đã có. Giới hạn compartment/stack và request.permission khi OCI hỗ trợ; không cấp quyền Destroy hay quản trị tài khoản. Stack hiện ở root nên việc giới hạn phạm vi thực tế cần kiểm định IAM trong tenancy trước; nếu không thể thu hẹp hợp lý, không bật provisioning. Không coi policy mẫu monitor là quyền đủ cho Apply.
3. Xác nhận Home Region, tài khoản vẫn Free Tier không nâng cấp, usage theo tháng và tất cả boot/block volumes. Hạn mức A1 1.500 OCPU-giờ, 9.000 GB-giờ, 200 GB storage; 31 ngày × cấu hình = 1.488 và 8.928. Kiểm tra default boot <=50 GB, image miễn phí, network/băng thông trong hạn mức, VPU không tăng. OCI service limits không thay cho kiểm chứng hóa đơn. Không chạy provisioning khác đồng thời trong cùng tenancy. Cost Guard kiểm tra quota trực tiếp và thêm xác nhận thủ công về billing, không phải bảo đảm 0đ tuyệt đối.
4. Review subnet, Internet Gateway, ingress TCP 22 chỉ từ IP quản trị phù hợp, SSH key authentication, không mở cổng khác; xem lại Run Command nếu không dùng. Thay đổi stack phải review + cập nhật hash mới có kiểm soát. Không thay đổi stack hiện tại tự động.
5. Kiểm tra live stack và job ZIP API trả đúng `main.tf` đã review; nếu API đóng gói thêm file, guard sẽ chặn, cần review lại định dạng. Plan phải có duy nhất instance đã pin và không thay đổi/xóa tài nguyên. Kế hoạch cũ hơn 2 giờ được thay bằng Plan mới. `FROM_PLAN_JOB_ID` bắt buộc, không dùng `AUTO_APPROVED`.
6. Tạo environment `oci-provision` hạn chế main, secret riêng và phê duyệt bảo mật. Điền `OCI_APPROVAL_JSON` từ `activation/approval.example.json` với thời gian UTC, `window_start` phải đúng dạng UTC chuẩn `+00:00`; chỉ đổi cờ sau khi có bằng chứng thật. Approval tối đa 24 giờ; hết hạn phải đánh giá lại và phê duyệt mới, không được kéo dài tự động. Không bật nếu còn cờ false.
7. Chỉ sau khi nghiệm thu live dry-run và có phê duyệt explicit mới copy template vào `.github/workflows/provision.yml`, tắt monitor riêng để không tốn lượt trùng, bật biến `OCI_APPLY_ENABLED`. Kịch bản chạy tiếp theo dùng cùng concurrency group, OCI job history và retry token xác định. Bất kỳ Apply thất bại không nhận diện rõ out-of-capacity đều dừng. Kiểm tra lại inventory và job trước submit. Không tự xóa, sửa, đổi shape, đổi region, nâng cấp hay tạo stack khác. Nếu API timeout không rõ kết quả, kiểm tra job history trước khi mở circuit.

## 4. Dừng, kiểm tra và nhật ký

- Đặt `OCI_MONITOR_ENABLED=false` và `OCI_APPLY_ENABLED=false` để dừng lượt mới; tắt workflow ở Actions để dừng lịch hẳn. Không hủy job OCI đang chạy một cách mù quáng; kiểm tra Console trước.
- Cửa sổ 14 ngày từ `OCI_WINDOW_START` (tối đa 672 lượt theo lịch lý tưởng). Các lượt sau hạn sẽ không gọi OCI. Workflow cron vẫn có thể khởi động runner để kiểm tra cửa sổ cho đến khi tắt. Cần budget Actions riêng; không cam kết miễn phí CI. Nếu thất bại hoặc canceled, circuit breaker giữ chặn trong cửa sổ hiện tại. Để mở lại, audit lỗi và tạo cửa sổ mới với phê duyệt mới; không tự reset để né giới hạn.
- Sau Apply thành công: đối chiếu job và instance RUNNING đúng shape/CPU/RAM. Nếu chưa xác minh được, dừng an toàn, không tạo lần nữa. Không tự tuyên bố SSH đã hoạt động. Không tự disable workflow qua token có quyền ghi (least privilege); lượt sau không submit job mới nếu thấy Apply đã thành công. Khi thấy `STOP_APPLIED_VERIFIED`, tắt lịch bằng UI, kiểm tra Console và thử SSH.
- Audit JSONL và Actions summary; lưu artifact 14 ngày, chỉ lưu trạng thái và request ID, không xuất raw config/credentials/log OCI. GitHub có thể gửi thông báo workflow theo cài đặt tài khoản; không có email/webhook thành công riêng được cấu hình.
- Hai môi trường không dùng chung credentials. Không đặt khóa OCI trong repository-level secrets nếu cần tách quyền môi trường.

## Tài liệu chính thức

- Always Free: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- Capacity SDK: https://docs.oracle.com/en-us/iaas/tools/python-sdk-examples/latest/core/create_compute_capacity_report.py.html
- Core IAM: https://docs.oracle.com/en-us/iaas/Content/Identity/Reference/corepolicyreference.htm
- RM Apply: https://docs.oracle.com/en-us/iaas/Content/ResourceManager/Tasks/create-job-apply.htm
- RM Security: https://docs.oracle.com/en-us/iaas/Content/Security/Reference/resourcemanager_security.htm
- Limits: https://docs.oracle.com/en-us/iaas/Content/General/service-limits/overview.htm

## Local tests

`python -m unittest discover -s tests -v` (stdlib only, no network). `python engine.py hash-stack <Oracle-stack.zip>` to verify the reviewed main.tf fingerprint. Do not run provision locally unless all activation gates are satisfied; GitHub history/concurrency protections are not applied when running directly from a terminal.


**Execution boundary:** private GitHub Free environment protection is not established. See OWNER_SETUP.md latest correction and owner_diagnostic.py. No write credentials or activation until a supported secure boundary is verified.

## Owner-approved narrow repairs — 2026-12-09
Owner approved only GetJobTfPlan read permission and boot storage update (50 GB/10 VPU). Local CLI session validated; SDK preflight verified existing stack and policy ETags, six original statements, original hash and exact candidate hash, Terraform version 1.5.x. UpdatePolicy returned HTTP 200, readback PASS: all six original statements preserved; exactly one statement added: Allow group ai-provisioners to read orm-jobs in tenancy where request.operation='GetJobTfPlan'. No write or manage permission added. UpdateStack returned HTTP 200, readback PASS: current main.tf SHA-256 3ceebb317ee66feabb8694d25b148a446cb040eae77184429272e6ed478f2991; two fields only (boot_volume_size_in_gbs=50, boot_volume_vpus_per_gb=10); identity, compartment, display name, description, variables, Terraform version, tags, lifecycle, and two-job history unchanged; no CreateJob. Both writes used fresh if-match ETags, no retries. Controller and inactive approval samples updated to verified new hash; all approval booleans remain false. Old hash c9fcfd034cd9d3f497c989a687dc75b49b61833d3bb917edbf92e0419048c932 is historical only and must be rejected by production approval and verify_plan. Owner diagnostic can inspect old job only read-only and explicitly reports hash mismatch. Existing readiness workflow triggered by this commit to verify monitor read permission and new source; historical hash mismatch is expected until fresh Plan. CI pending until verified; no assertion of success yet. No VPS, Apply, new identity, billing upgrade, or PLAN submitted. Exact free eligibility, isolated PLAN-only authority and explicit PLAN approval remain blockers. No credentials stored in repository. Preserve original capacity monitor and all activation interlocks.
