# Implementation Plan: Hệ thống Thông báo (Notifications) — V1

Source spec: `spec/SPEC-notifications.md`

## Overview

Triển khai hệ thống **Notification V1** đầy đủ cho nền tảng mạng xã hội Fakebook theo kiến trúc Event-Driven Outbox hai chặng: tách microservice độc lập **`notificationService` (port `8087`, schema `notification_service`)** tiêu thụ 4 Kafka domain topics (`friend-request-events`, `post-reaction-events`, `comment-events`, `comment-reaction-events`), lưu trữ bền vững và chống trùng lặp tại MariaDB, hydrate thông tin người thực hiện qua internal batch API của `userService` kết hợp Redis cache, sau đó đẩy sự kiện realtime qua topic `notification-realtime-events` tới **API Gateway** đã nâng cấp **`RealtimeEventHub` sang Redis Pub/Sub** để phát SSE an toàn trên mô hình đa pod tới **React 19 SPA** (`NavBar` badge, `NotificationsDropdown`, đồng bộ đa tab và deep-link `/posts/:postId`).

---

## Architecture Decisions

1. **Tách microservice độc lập `notificationService` (`:8087`, schema `notification_service`)**: Tuân thủ `ADR-001` (Database-per-Service), tránh tranh chấp connection pool và tải ghi/đọc với `userService`.
2. **Event-Driven Outbox hai chặng (Domain → Persist → Realtime Push)**:
   - Chặng 1: `userService`, `postService`, `commentService` ghi DB + Namastack Outbox trong cùng `@Transactional` → Kafka domain topics → `notificationService`.
   - Chặng 2: `notificationService` ghi bảng `notifications` + Namastack Outbox trong cùng `@Transactional` → `notification-realtime-events` → `gateway` → Redis Pub/Sub (`fakebook:realtime:events`) → SSE client. Đảm bảo client luôn nhận `notificationId` đã commit DB và `unreadCount` nhất quán.
3. **Nâng cấp `gateway` `RealtimeEventHub` sang Redis Pub/Sub trước (Fail Fast)**: Tái sử dụng `ReactiveStringRedisTemplate` và pattern `PresenceBus` + `PresenceRedisConfiguration` sẵn có để mở khóa `replicas >= 2` và đảm bảo Cross-Pod SSE delivery (AC-08).
4. **Tương thích ngược tuyệt đối trên Kafka topics hiện có**:
   - Cập nhật `FriendRequestEventConsumerConfiguration` tại `gateway` bỏ qua (no-op) các event type khác `FRIEND_REQUEST_CREATED` *trước khi* `userService` phát `FRIEND_REQUEST_ACCEPTED`.
   - Mở rộng `PostReactionChangedEvent` và `CommentChangedEvent` theo kiểu additive (chỉ thêm trường optional), không làm vỡ `ReactionEventConsumerConfiguration` và `CommentEventConsumerConfiguration` của `gateway`.
   - Tách `COMMENT_REACTION_CHANGED` sang topic riêng `comment-reaction-events` (cần thêm `OutboxKafkaRoutingConfiguration` cho `commentService`).
5. **Idempotency & Chống spam bằng Constraint DB**:
   - `UNIQUE (source_event_id, recipient_id)` bảo đảm idempotency tuyệt đối cho at-least-once Kafka delivery (kể cả trường hợp 1 sự kiện reply tạo 2 thông báo cho 2 người nhận khác nhau).
   - `UNIQUE (recipient_id, dedup_key)` dùng cho `POST_REACTED:{postId}:{actorId}` và `COMMENT_REACTED:{commentId}:{actorId}` để upsert khi đổi cảm xúc mà không tạo bản ghi trùng hoặc đẩy lại `unread` nếu đã đọc.
6. **Actor Hydration qua Internal Batch API + Redis Cache**: Bổ sung `POST /api/internal/user-profiles/batch` (`ROLE_INTERNAL`, tối đa 50 IDs) tại `userService`; `notificationService` cache `notif:actor:{userId}` (TTL 5 phút) và fallback về `"Người dùng Fakebook"` / `avatarMediaId: null` khi `userService` tạm gián đoạn.
7. **Deep-link `/posts/:postId` với Graceful Fallback**: Frontend bổ sung route `/posts/:postId` (hỗ trợ `?commentId=...`) gọi `GET /services/postservice/api/posts/{id}` + `hydratePosts`, hiển thị thông báo thân thiện khi bài viết bị xóa hoặc đổi sang `PRIVATE` (`403`/`404`).
8. **Scope `COMMENT_REACTED` ở V1**: Triển khai đầy đủ backend (`commentService` phát event + `notificationService` lưu & trả DTO + frontend render icon/text thông báo `COMMENT_REACTED`), giữ nguyên việc nối UI `CommentProvider.toggleLike` sang backend ở backlog V2 theo Mục 15 của đặc tả.

---

## Dependency Graph

```text
[T1: DB + notificationService Scaffold + Liquibase]
        │
        ▼
[T2: Security + AccountAccessFilter + Domain/Repo]     [T3: Gateway Redis Pub/Sub SSE + Safe FriendRequestConsumer]
        │                                                       │       │                       │
        ├──────────────────────────────┐                        │       │                       │
        │                              ▼                        ▼       │                       ▼
        │               [T4: userService Batch API & FRIEND_REQUEST_ACCEPTED]   [T10: commentService Events & Outbox Routing]
        │                              │                                │                       │
        ▼                              ▼                                │                       ▼
[T5: ActorProfileResolver + UnreadCache + Outbox Producer]              │       [T11: notificationService Comment & Reaction Consumers]
        │                              │                                │                       │
        ├──────────────────────────────┼────────────────────────────────┘                       │
        ▼                              ▼                                                        │
[T6: FriendRequest Consumer (Notif) + NotificationRealtime Consumer (GW)]                       │
        │                              │                                                        │
        ├──────────────────────────────┼───────────────────────┐                                │
        ▼                              ▼                       ▼                                │
[T7: REST GET List/Cursor & Unread]   [T9: postService Event + PostReaction Consumer]           │
        │                                                                                       │
        ▼                                                                                       │
[T8: REST Mark Read/Unread/ReadAll + Multi-Tab SSE Sync + ResourceIT]                           │
        │                                                                                       │
        ▼                                                                                       │
[T12: Frontend notificationService + realtimeService + NotificationProvider]                    │
        │                                                                                       │
        ▼                                                                                       │
[T13: Frontend NavBar Badge + NotificationsDropdown + Browser Tests]                            │
        │                                                                                       │
        ▼                                                                                       │
[T14: Frontend /posts/:postId + Comment Highlight + 403/404 Fallback]                           │
        │                                                                                       │
        ├───────────────────────────────────────────────────────┬───────────────────────────────┘
        ▼                                                       ▼
[T15: Metrics (Prometheus) & Retention Cleanup Job]    [T16: K8s Manifests, CI/CD GitOps (8 images) & Gateway Replicas]
```

### Parallelization Opportunities

- **An toàn chạy song song:**
  - `T1 → T2` (`notificationService` nền tảng) song song với `T3` (`gateway` Redis Pub/Sub SSE).
  - Sau khi xong `T3` & `T5`: Nhánh **REST API (`T7 → T8`)** có thể chạy song song với nhánh **Post Reaction (`T9`)** và nhánh **Comment/CommentReaction (`T10 → T11`)**.
  - `T15` (Metrics & Retention Job) có thể chạy song song với `T13` / `T14` (Frontend UI).
- **Bắt buộc tuần tự:**
  - `T3` **phải hoàn thành trước** `T4` (Gateway phải bỏ qua non-`FRIEND_REQUEST_CREATED` trước khi `userService` phát `FRIEND_REQUEST_ACCEPTED`).
  - `T1 → T2 → T5 → T6` (DB/Liquibase → Domain/Repo → Outbox/Cache → Consumers).
  - `T10 → T11` (Schema event tại `commentService` trước khi nối consumer tại `notificationService`).
  - `T12 → T13 → T14` (Frontend store/SSE → Dropdown UI → Deep-link page).
  - `T16` chạy sau khi tất cả service & test đã ổn định (vì `scripts/gitops/release.py` yêu cầu đủ 8 image digests khi bật CI).

---

## Task List

> Chi tiết đầy đủ Acceptance Criteria, Verification commands, Dependencies và Files của từng task được ghi trong `tasks/todo.md`. Mọi task phải đạt cả Acceptance Criteria riêng lẫn Definition of Done chung của dự án (`.agents/skills/planning-and-task-breakdown/references/shared/definition-of-done.md`).

### Phase 1: Foundation & Multi-Pod SSE (High-Risk Early)
- [ ] **Task 1:** Khởi tạo DB `notification_service` & khung Maven/Spring Boot + Liquibase cho `notificationService` (M)
- [ ] **Task 2:** Triển khai Security (`JWT`, `ROLE_INTERNAL`), `AccountAccessFilter` và `Notification` Domain/Repository (M)
- [ ] **Task 3:** Nâng cấp Gateway `RealtimeEventHub` sang Redis Pub/Sub, mở rộng `RealtimeEvent` & siết bảo mật SSE (M)

### Checkpoint 1: Foundation & Multi-Pod SSE (Sau Tasks 1–3)
- [ ] `notificationService` khởi động sạch với profile `dev`, Liquibase tạo đủ bảng `notifications` + 2 unique constraints + 3 indexes + 3 bảng Outbox
- [ ] `gateway` pass toàn bộ test cũ + Cross-Pod SSE Integration Test (AC-08) và chặn broadcast `NOTIFICATION_*`
- [ ] Review cùng human trước khi sang Phase 2

### Phase 2: Vertical Slice 1 — Luồng Thông báo Kết bạn (End-to-End Backend)
- [ ] **Task 4:** Thêm internal batch profile API & phát `FRIEND_REQUEST_ACCEPTED` tại `userService` (S)
- [ ] **Task 5:** Triển khai `ActorProfileResolver` (Redis cache + fallback), `NotificationUnreadCache` & Outbox publisher tại `notificationService` (M)
- [ ] **Task 6:** Triển khai consumer `friend-request-events` tại `notificationService` & consumer `notification-realtime-events` tại `gateway` (M)

### Checkpoint 2: End-to-End Friend Notification Pipeline (Sau Tasks 4–6)
- [ ] Gửi/chấp nhận lời mời kết bạn ở `userService` → tạo bản ghi trong DB `notification_service` → đẩy SSE `notification-created` tới đúng `recipientId` qua Gateway (AC-01, AC-02)
- [ ] Kiểm tra tương thích ngược `FriendRequestToast` (`friend-request-created`) vẫn hoạt động bình thường (AC-10)

### Phase 3: Vertical Slice 2 — REST API Thông báo & Đồng bộ Trạng thái Đọc/Chưa đọc
- [ ] **Task 7:** Triển khai `GET /api/notifications` (cursor pagination, lọc `ALL`/`UNREAD`) & `GET /api/notifications/unread-count` (M)
- [ ] **Task 8:** Triển khai `PATCH /{id}/read`, `PATCH /{id}/unread`, `POST /read-all` (`before`) & đồng bộ đa tab SSE + `NotificationResourceIT` (M)

### Checkpoint 3: Notification REST API & Security Gate (Sau Tasks 7–8)
- [ ] `NotificationResourceIT` pass đầy đủ: cursor pagination, filter `ALL`/`UNREAD`, idempotency read/unread, `before` timestamp, IDOR `404`, `ROLE_INTERNAL` `403`, suspended account `403` (AC-06, AC-09)
- [ ] Review cùng human trước khi mở rộng sang các tương tác bài viết/bình luận

### Phase 4: Vertical Slice 3 — Tương tác Bài viết & Bình luận
- [ ] **Task 9:** Mở rộng additive `PostReactionChangedEvent` tại `postService` & consumer `post-reaction-events` tại `notificationService` (M)
- [ ] **Task 10:** Thêm `OutboxKafkaRoutingConfiguration`, mở rộng `CommentChangedEvent` & phát `CommentReactionChangedEvent` tại `commentService` (M)
- [ ] **Task 11:** Triển khai consumers `comment-events` & `comment-reaction-events` tại `notificationService` (chống đúp reply + idempotency/DLQ IT) (M)

### Checkpoint 4: All 6 Notification Event Types & Fault Tolerance (Sau Tasks 9–11)
- [ ] Đạt đầy đủ AC-03, AC-04, AC-05, AC-07 (self-action filter, dedup reply `postAuthor == parentCommentAuthor`, upsert đổi reaction, replay `eventId` 3 lần → 1 bản ghi, payload lỗi → retry 3 lần → DLQ)
- [ ] Toàn bộ test hiện có của `gateway`, `userService`, `postService`, `commentService` vẫn xanh (AC-10)

### Phase 5: Frontend UI, Deep-Link, Observability & Hạ tầng Vận hành
- [ ] **Task 12:** Tầng dữ liệu & Realtime Notification trên Frontend (`notificationService`, `realtimeService`, `NotificationProvider`) (M)
- [ ] **Task 13:** Giao diện `NavBar` Badge & `NotificationsDropdown` đầy đủ (filter, mark read/unread, mark all read, pagination, browser tests) (M)
- [ ] **Task 14:** Trang chi tiết bài viết `/posts/:postId`, highlight bình luận đích & graceful fallback `403`/`404` (S)
- [ ] **Task 15:** Prometheus Metrics & Scheduled Retention Cleanup Job (90 ngày) (S)
- [ ] **Task 16:** Hạ tầng K8s, Secret Sync, CI/CD GitOps (8 images) & Gateway Multi-Pod Scaling (M)

### Checkpoint 5: Release Readiness & Final Acceptance (Sau Tasks 12–16)
- [ ] Tất cả 10 tiêu chí nghiệm thu `AC-01` .. `AC-10` đạt trên môi trường local full-stack qua Gateway
- [ ] `kubectl kustomize` cho `local`/`staging`, `scripts/gitops` unit tests, `npx tsc --noEmit`, `npm run build` và toàn bộ Maven `verify` đều pass
- [ ] Kiểm tra trace Zipkin xuyên suốt `Producer -> Kafka -> NotificationService -> Gateway`
- [ ] Review tổng thể với human trước khi merge/deploy

---

## Risks and Mitigations

| Risk | Impact | Mitigation |
| :--- | :---: | :--- |
| `gateway` `FriendRequestEventConsumerConfiguration` ném `IllegalArgumentException` khi nhận `FRIEND_REQUEST_ACCEPTED` → đẩy sang DLQ | High | Bắt buộc hoàn thành **Task 3** (bỏ qua non-`FRIEND_REQUEST_CREATED`) trước **Task 4**; viết unit/contract test xác minh no-op. |
| Độ trễ Outbox polling (`commentService` đang cấu hình `polling-interval: 2000ms`) ảnh hưởng NFR P95 < 1.5s | Med | Đảm bảo `namastack.outbox.multicaster.publish-after-save: true` bật ở tất cả producers và hạ `polling-interval` fallback xuống `500ms-1000ms` ở `notificationService` (kiểm đo P95 thực tế ở Checkpoint 4). |
| Race condition giữa 2 event song song cùng `dedup_key` (user đổi reaction nhanh liên tục) gây `DataIntegrityViolationException` | Med | Partition key theo `post-reaction-{postId}` / `comment-reaction-{commentId}` đảm bảo thứ tự trong cùng partition; bổ sung xử lý catch `DataIntegrityViolationException` (retry lookup hoặc no-op khi trùng `(source_event_id, recipient_id)`). |
| `scripts/gitops/release.py` và `.github/workflows/ci.yml` đang kiểm tra cứng **7 images** → thêm `notificationService` sẽ làm fail job `validate-config` / `promote-*` nếu cập nhật thiếu đồng bộ | High | Gom toàn bộ cập nhật K8s manifests, `external-secrets.yaml`, `sync-local-secrets.ps1`, `.github/workflows/ci.yml`, `scripts/gitops/release.py` và `test_release.py`/`test_local_release.py` vào **Task 16** làm một thay đổi nguyên tử và verify bằng `kubectl kustomize` + `unittest`. |
| Mở khóa Gateway `replicas >= 2` làm rò rỉ hoặc mất SSE nếu `LettuceConnectionFactory` chưa eager init hoặc Redis reconnect bị đứt subscription | High | Áp dụng `Retry.backoff` giống `PresenceBus`, giữ `PresenceRedisConfiguration` eager init, và viết Cross-Pod SSE Integration Test với Testcontainers Redis ngay trong **Task 3**. |
| `userService` chậm hoặc tạm ngừng làm chậm `GET /api/notifications` hoặc chặn consumer | Med | Cache Redis `notif:actor:{userId}` TTL 5m + circuit breaker/timeout ngắn (connect 1.5s, read 2-3s) + fallback trả `"Người dùng Fakebook"` và `avatarMediaId: null` trong **Task 5**. |
| Comment chưa tải hết (pagination/collapsed replies) khi user deep-link tới `/posts/:postId?commentId=...` | Med | Trong **Task 14**, truyền `highlightCommentId` xuống `CommentSection`, tự động mở danh sách comment & nhánh reply chứa `commentId` (nếu có trong dữ liệu đã tải), cuộn mượt tới comment đó và giữ fallback không crash nếu comment đã bị xóa. |

---

## Open Questions

Các quyết định kiến trúc mặc định đã tuân theo phương án đề xuất trong `spec/SPEC-notifications.md`. Trước khi thực thi **Task 13** và **Task 16**, xác nhận nhanh 3 điểm vận hành/UX sau (nếu cần điều chỉnh khỏi mặc định):

1. **`FriendRequestToast` ở góc dưới trái (Task 13):** Mặc định giữ chạy song song với `NotificationsDropdown` (không đổi hành vi cũ của `useFriendRequestRealtime.ts`) để giảm rủi ro hồi quy; xác nhận nếu muốn hợp nhất hoàn toàn sang `notification-created`.
2. **Chính sách khi vượt giới hạn 5 kết nối SSE/user trên Gateway (Task 3):** Mặc định từ chối kết nối thứ 6 bằng `429 Too Many Requests` (tương thích sẵn với nhánh retry `response.status === 429` trong `frontend/src/services/realtimeService.ts`); xác nhận nếu muốn đóng kết nối cũ nhất thay vì trả `429`.
3. **Năng lực Staging VM cho `notificationService` + Gateway 2 replicas (Task 16):** Xác nhận trước khi merge **Task 16** lên nhánh `staging` rằng staging cluster đã cấu hình secret `fakebook/staging/notificationservice` trong SecretStore và DB `notification_service` đã chạy `rds-bootstrap.sql`.
