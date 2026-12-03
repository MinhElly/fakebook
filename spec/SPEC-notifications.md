# Spec: Hệ thống Thông báo (Notifications) — V1

> **Trạng thái:** Proposed (Chờ phê duyệt trước khi sang Phase 2: Plan)  
> **Phạm vi tài liệu:** Đặc tả kỹ thuật toàn diện — chưa sửa đổi source code.  
> **Ngày lập:** 2026-12-02  
> **Phân tích dựa trên:** Source code hiện tại trong monorepo `fakebook` (`gateway`, `userService`, `postService`, `commentService`, `frontend`, `infrastructure`, `docs`).

---

## 0. Giả định cần xác nhận (Surfaced Assumptions)

Trước khi bước sang giai đoạn lập kế hoạch (Phase 2), bản đặc tả này dựa trên các giả định sau — vui lòng chỉnh sửa nếu không đúng với định hướng của team:

1. **Tách microservice độc lập (`notificationService`, port `8087`, schema `notification_service`)** theo đúng chuẩn `ADR-001` (Database-per-Service) của Fakebook, thay vì nhúng bảng notification vào `userService` hoặc `gateway`.
2. **Tái sử dụng kênh SSE hiện có tại Gateway (`GET /api/realtime/events`)** thông qua `@microsoft/fetch-event-source` (đính kèm `Authorization: Bearer <jwt>`), đồng thời nâng cấp `RealtimeEventHub` từ in-memory sang **Redis Pub/Sub** (phù hợp với `docs/02-architecture/realtime-sse-redis-pubsub-design.md`) để hỗ trợ multi-pod Gateway.
3. **Phạm vi "tương tác bài viết và bình luận" bao gồm 4 hành động cụ thể:**
   - Thả/đổi cảm xúc trên bài viết (`POST_REACTED` — `LIKE/LOVE/HAHA/WOW/SAD/ANGRY`).
   - Bình luận gốc trên bài viết (`POST_COMMENTED`).
   - Phản hồi bình luận (`COMMENT_REPLIED`).
   - Thả/đổi cảm xúc trên bình luận (`COMMENT_REACTED`) — hỗ trợ ở backend (`CommentReactionService` đã tồn tại) và sẵn sàng hiển thị khi frontend nối API comment reaction.
4. **Hành động hủy/gỡ tương tác (`REMOVE` reaction, xóa bài viết/bình luận, hủy lời mời kết bạn)** không tạo thông báo mới; riêng trường hợp bài viết/bình luận bị xóa hoặc đổi sang `PRIVATE` sau khi thông báo đã phát sẽ được xử lý duyên dáng (graceful fallback) khi người dùng mở thông báo.
5. **Chưa gộp nhóm thông báo động (Notification Aggregation kiểu "A, B và 5 người khác đã thích...") trong V1** — V1 lưu 1 bản ghi cho mỗi sự kiện hợp lệ (có chống spam bằng upsert/dedup khi 1 user đổi loại reaction trên cùng 1 post/comment). Aggregation được đưa vào backlog V2.
6. **Chưa thêm route độc lập `/posts/:postId` bắt buộc ở V1 nếu muốn giữ UX modal**, nhưng đặc tả đề xuất mở `PostDetailModal` (hoặc hỗ trợ route `/posts/:postId` mở chi tiết bài viết) khi người dùng click vào thông báo bài viết/bình luận (xem *Open Questions*).

---

## 1. Kiểm tra Chức năng Hiện có & Phân tích Khoảng trống (Current State Audit & Gap Analysis)

### 1.1. Tổng hợp hiện trạng trong source code

| Thành phần | Hiện trạng đã có trong source code | Bằng chứng mã nguồn | Khoảng trống (Gap) cho Notification |
| :--- | :--- | :--- | :--- |
| **Gateway Realtime SSE** | Đã có endpoint `GET /api/realtime/events` (`text/event-stream`), xác thực JWT (`@AuthenticationPrincipal Jwt`), heartbeat 20s, kiểm tra trạng thái tài khoản mỗi frame (`directory.community(...)`), lọc theo `recipientId == null \|\| currentUserId.equals(recipientId)`. | `gateway/.../web/rest/RealtimeResource.java`<br/>`gateway/.../realtime/RealtimeEventHub.java`<br/>`gateway/.../realtime/RealtimeEvent.java` | 1. `RealtimeEventHub` dùng `Sinks.Many` in-memory → không chạy được khi Gateway `replicas > 1` (`infrastructure/k8s/base/gateway.yaml` bị khóa `replicas: 1`).<br/>2. Chưa có consumer lắng nghe `notification-realtime-events` từ Notification Service.<br/>3. `RealtimeEvent` chưa mang payload notification (`notificationId`, `unreadCount`, `type`, `entityId`, `previewText`...). |
| **Gateway Kafka Consumers** | Đã có 3 consumer cho realtime UI:<br/>- `friendRequestEventConsumer` (`friend-request-events`, group `gateway`)<br/>- `reactionEventConsumer` (`post-reaction-events`, group `gateway`)<br/>- `commentEventConsumer` (`comment-events`, group `gateway`)<br/>Và `presenceFriendshipConsumer` (`friendship-events`, group `gateway-presence-permissions`). | `gateway/.../broker/FriendRequestEventConsumerConfiguration.java`<br/>`gateway/.../broker/ReactionEventConsumerConfiguration.java`<br/>`gateway/.../broker/CommentEventConsumerConfiguration.java`<br/>`gateway/src/main/resources/config/application-kafka.yml` | 1. `FriendRequestEventConsumerConfiguration` **ném `IllegalArgumentException` nếu `eventType != "FRIEND_REQUEST_CREATED"`** → nếu phát thêm `FRIEND_REQUEST_ACCEPTED` lên cùng topic mà không cập nhật consumer sẽ bị đẩy sang DLQ!<br/>2. `ReactionEventConsumerConfiguration` và `CommentEventConsumerConfiguration` phát `RealtimeEvent` với `recipientId = null` (broadcast toàn bộ user đang online để refresh đếm reaction/comment trên feed), **không dùng được cho notification cá nhân hóa**.<br/>3. `CommentEventConsumerConfiguration` cũng ném lỗi nếu `eventType != "COMMENT_CHANGED"`. |
| **Gateway Redis Pub/Sub** | Đã có hạ tầng `ReactiveStringRedisTemplate` và pattern Pub/Sub trong `PresenceBus` + eager init `LettuceConnectionFactory` trong `PresenceRedisConfiguration`. Đã có tài liệu thiết kế multi-pod SSE. | `gateway/.../presence/PresenceBus.java`<br/>`gateway/.../presence/PresenceRedisConfiguration.java`<br/>`docs/02-architecture/realtime-sse-redis-pubsub-design.md` | Thiết kế Redis Pub/Sub cho `RealtimeEventHub` mới ở dạng tài liệu đề xuất, **chưa triển khai trong code**. |
| **User Service (`userService`)** | - `sendFriendRequest()` đã phát `FriendRequestCreatedEvent` (`FRIEND_REQUEST_CREATED`) qua Namastack Outbox → `friend-request-events`.<br/>- `acceptFriendRequest()` phát `FriendshipUpdatedEvent.created(sender.getId(), receiver.getId())` (`FRIENDSHIP_CREATED`) qua Outbox → `friendship-events`.<br/>- Có sẵn `/api/user-profiles/public?id.in=...` và `/api/internal/accounts/{subject}`. | `userService/.../service/FriendRequestService.java`<br/>`userService/.../service/FriendRequestRealtimePublisher.java`<br/>`userService/.../service/FriendshipEventPublisher.java`<br/>`userService/.../config/OutboxKafkaRoutingConfiguration.java` | 1. `acceptFriendRequest()` **chưa phát sự kiện rõ ngữ nghĩa `FRIEND_REQUEST_ACCEPTED`** (chỉ có `FRIENDSHIP_CREATED` với `{userId, friendId}`, thiếu `requestId`, thiếu phân biệt tường minh `actorId` là người chấp nhận vs `recipientId` là người gửi lời mời ban đầu).<br/>2. Chưa có endpoint internal batch profile lookup `/api/internal/user-profiles/batch` (hiện chỉ có `/api/user-profiles/public` dành cho user JWT, không cho `ROLE_INTERNAL`). |
| **Post Service (`postService`)** | - `setReaction()` và `removeCurrentUserReaction()` đã phát `PostReactionChangedEvent` (`POST_REACTION_CHANGED`) qua Namastack Outbox → `post-reaction-events`.<br/>- Đã có `PostService` phát `post-events` (`POST_CREATED/UPDATED/DELETED`) và hỗ trợ `taggedUserIds`. | `postService/.../service/PostReactionService.java`<br/>`postService/.../service/event/PostReactionChangedEvent.java`<br/>`postService/.../config/OutboxKafkaRoutingConfiguration.java` | 1. `PostReactionChangedEvent` hiện **chỉ có `(postId, action, occurredAt)`** — **thiếu `actorUserId`, `postAuthorId`, `reactionType`, `previousReactionType` và `postContentPreview`**.<br/>2. Legacy method `PostReactionService.save()` không phát event.<br/>3. Không thể xác định người nhận thông báo (`postAuthorId`) hay lọc self-reaction nếu không bổ sung payload. |
| **Comment Service (`commentService`)** | - `createComment()`, `updateComment()`, `deleteComment()`, `replyToComment()` đã phát `CommentChangedEvent` (`COMMENT_CHANGED`) qua Namastack Outbox → `comment-events` (`default-topic`).<br/>- Có sẵn bảng `post_cache` (lưu `id`, `author_id`, `visibility`, `status`) và `PostCacheResolver`.<br/>- Đã có `CommentReactionService.toggleReaction()` và `POST /api/comment-reactions/toggle`. | `commentService/.../service/CommentService.java`<br/>`commentService/.../service/CommentReactionService.java`<br/>`commentService/.../service/event/CommentChangedEvent.java`<br/>`commentService/.../domain/PostCache.java`<br/>`commentService/src/main/resources/config/application.yml` | 1. `CommentChangedEvent` hiện **chỉ có `(postId, action, occurredAt)`** — **thiếu `commentId`, `actorUserId`, `postAuthorId`, `parentCommentId`, `parentCommentAuthorId`, `contentPreview`**.<br/>2. `CommentReactionService.toggleReaction()` **chưa phát bất kỳ Kafka event nào**.<br/>3. `commentService` chưa có `OutboxKafkaRoutingConfiguration` (đang dùng duy nhất `default-topic: comment-events`). |
| **Notification Service** | **Chưa tồn tại.** Không có service, không có database schema `notification_service`, không có REST API lưu trữ/đọc/đánh dấu đã đọc. | `fakebook-master.jdl`<br/>`infrastructure/mariadb/init/01-create-databases.sh`<br/>`infrastructure/k8s/base/kustomization.yaml` | Cần thiết kế mới hoàn chỉnh: service, DB schema, Liquibase, Kafka consumers, Outbox producer, REST API, Redis cache, K8s/Docker/Consul config. |
| **Frontend (`frontend`)** | - `NavBar.tsx` đã có nút chuông thông báo và **badge số chưa đọc đang bị comment-out**.<br/>- `NotificationsDropdown.tsx` hiện chỉ là **placeholder** (*"Thông báo mới sẽ xuất hiện sau khi dịch vụ thông báo được kết nối"*).<br/>- `RealtimeProvider.tsx` + `realtimeService.ts` đã quản lý kết nối SSE `/api/realtime/events` (tự refresh token Keycloak, exponential backoff retry).<br/>- `useFriendRequestRealtime.ts` + `FriendRequestToast.tsx` chỉ hiển thị toast tạm thời khi nhận `FRIEND_REQUEST_CREATED` (không lưu lịch sử).<br/>- `utils/notifIcon.ts` và `types/index.ts` mới chỉ có stub `Notification` kiểu demo (`id: number`).<br/>- `CommentProvider.toggleLike()` hiện là mock local state, chưa gọi `POST /api/comment-reactions/toggle`. | `frontend/src/components/navbar/NotificationsDropdown.tsx`<br/>`frontend/src/components/navbar/NavBar.tsx`<br/>`frontend/src/providers/RealtimeProvider.tsx`<br/>`frontend/src/services/realtimeService.ts`<br/>`frontend/src/hooks/useFriendRequestRealtime.ts`<br/>`frontend/src/routes.tsx` | 1. Chưa có `NotificationProvider`, `notificationService.ts`, `notificationStore` kết nối API & SSE.<br/>2. Chưa có UI danh sách thông báo (filter Tất cả / Chưa đọc, trạng thái đọc/chưa đọc, đánh dấu đã đọc 1 item / tất cả, phân trang vô hạn / "Xem thêm", badge real-time).<br/>3. `routes.tsx` chưa có route `/posts/:postId` để deep-link tới bài viết/bình luận khi bấm vào thông báo. |
| **Nginx & Hạ tầng** | `infrastructure/nginx/nginx.conf.template` **đã cấu hình riêng `location /api/realtime/`** với `proxy_buffering off`, `proxy_cache off`, `proxy_read_timeout 3600s`, `X-Accel-Buffering no`, forward `Authorization`. | `infrastructure/nginx/nginx.conf.template` (lines 136-155) | Cần bổ sung database `notification_service` + user `notification_user` trong `01-create-databases.sh` và `rds-bootstrap.sql`, manifest K8s `notificationservice.yaml`, và mở khóa `replicas >= 2` cho `gateway.yaml` sau khi hoàn thành Redis Pub/Sub SSE. |

### 1.2. Bài học kiến trúc rút ra từ hiện trạng

1. **Không gửi realtime notification trực tiếp từ domain event thô tại Gateway**: Nếu Gateway đẩy SSE ngay khi `post-reaction-events` vừa tới mà `notificationService` chưa ghi DB xong, frontend sẽ không có `notificationId`, `unreadCount` sai lệch, và bấm "đánh dấu đã đọc" sẽ lỗi `404`. **Nguồn phát SSE cho Notification phải đi qua `notificationService` sau khi commit DB thành công.**
2. **Giữ tương thích ngược 100% với các luồng realtime sẵn có**: `PostProvider` (refresh số reaction/comment realtime trên bài viết đang mở) và `CommentProvider` (reload danh sách bình luận đang mở) vẫn cần nhận `POST_REACTION_CHANGED` và `COMMENT_CHANGED`; `useFriendRequestRealtime` vẫn có thể hoạt động song song hoặc được hợp nhất có kiểm soát. Mọi thay đổi schema event cũ phải là **additive (chỉ thêm trường optional)**, không đổi kiểu hay xóa trường cũ.

---

## 2. Mục tiêu & Yêu cầu Nghiệp vụ (Objective & Requirements)

### 2.1. Objective (Mục tiêu)
Xây dựng hệ thống **Notification** đầy đủ cho nền tảng mạng xã hội Fakebook cho phép người dùng:
- Nhận thông báo kịp thời (cả lưu trữ bền vững và đẩy realtime) khi có tương tác liên quan đến mình: lời mời kết bạn, chấp nhận kết bạn, cảm xúc trên bài viết, bình luận/phản hồi bình luận và cảm xúc trên bình luận.
- Quản lý trạng thái **đọc / chưa đọc** (badge tổng số chưa đọc, lọc chưa đọc, đánh dấu đã đọc/chưa đọc từng thông báo, đánh dấu tất cả đã đọc) đồng bộ giữa nhiều tab trình duyệt và sau khi tải lại trang.
- Điều hướng nhanh đến đúng ngữ cảnh (trang Lời mời kết bạn, trang cá nhân người chấp nhận kết bạn, hoặc bài viết/bình luận tương ứng) mà không làm lộ dữ liệu nhạy cảm hay nội dung bị thu hồi quyền truy cập.

### 2.2. Yêu cầu Chức năng (Functional Requirements)

#### A. Danh mục sự kiện sinh thông báo (Notification Triggers)

| Mã | Loại thông báo (`NotificationType`) | Hành động nguồn | Dịch vụ nguồn | Người nhận (`recipientId`) | Điều kiện bỏ qua / Chống trùng lặp |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **FR-01** | `FRIEND_REQUEST_RECEIVED` | User A gửi lời mời kết bạn cho User B (`POST /api/friend-requests/user/{B}`) | `userService` | User B (`receiverId`) | Không tạo nếu `senderId == receiverId`. |
| **FR-02** | `FRIEND_REQUEST_ACCEPTED` | User B chấp nhận lời mời kết bạn từ User A (`POST /api/friend-requests/{id}/accept`) | `userService` | User A (`senderId`) | Không tạo nếu `accepterId == senderId`. |
| **FR-03** | `POST_REACTED` | User A thả hoặc đổi cảm xúc (`LIKE`, `LOVE`, `HAHA`, `WOW`, `SAD`, `ANGRY`) lên bài viết của User B (`PUT /api/post-reactions/posts/{postId}`) | `postService` | Chủ bài viết (`postAuthorId`) | 1. Bỏ qua nếu `actorId == postAuthorId` (tự thả cảm xúc).<br/>2. Bỏ qua nếu `action == REMOVE` (gỡ cảm xúc không gửi thông báo mới).<br/>3. Nếu User A đổi cảm xúc (vd `LIKE` → `LOVE`) trên cùng bài viết: **cập nhật (upsert) bản ghi hiện có theo `dedup_key`** (`POST_REACTED:{postId}:{actorId}`) về `reactionType` mới, cập nhật `updatedAt`, **không tạo bản ghi trùng** (và không tăng `unreadCount` nếu bản ghi đó đang chưa đọc; nếu đã đọc trước đó thì giữ đã đọc để tránh spam toggle). |
| **FR-04** | `POST_COMMENTED` | User A tạo bình luận gốc (top-level, `parentCommentId == null`) lên bài viết của User B (`POST /api/comments/create`) | `commentService` | Chủ bài viết (`postAuthorId`) | Bỏ qua nếu `actorId == postAuthorId` (tự bình luận bài viết của mình). Chỉ tạo khi `action == CREATED` (không tạo lại khi `UPDATED` hoặc `DELETED`). |
| **FR-05** | `COMMENT_REPLIED` | User A trả lời bình luận của User C trên bài viết của User B (`POST /api/comments/reply`) | `commentService` | 1. Chủ bình luận cha (`parentCommentAuthorId`) → nhận `COMMENT_REPLIED`.<br/>2. Chủ bài viết (`postAuthorId`) → nhận `POST_COMMENTED` **nếu `postAuthorId != parentCommentAuthorId` và `postAuthorId != actorId`**. | 1. Bỏ qua gửi cho `parentCommentAuthorId` nếu `actorId == parentCommentAuthorId`.<br/>2. **Deduplication khi `postAuthorId == parentCommentAuthorId`**: chỉ gửi **duy nhất 1 thông báo `COMMENT_REPLIED`** cho User B (không gửi đúp cả `POST_COMMENTED` và `COMMENT_REPLIED`). |
| **FR-06** | `COMMENT_REACTED` | User A thả/đổi cảm xúc lên bình luận của User C (`POST /api/comment-reactions/toggle`) | `commentService` | Chủ bình luận (`commentAuthorId`) | 1. Bỏ qua nếu `actorId == commentAuthorId` hoặc `action == REMOVE`.<br/>2. Upsert theo `dedup_key` (`COMMENT_REACTED:{commentId}:{actorId}`) khi đổi loại cảm xúc, tương tự `FR-03`. |

#### B. Quản lý trạng thái Đọc / Chưa đọc & Danh sách Thông báo

- **FR-07 (Danh sách thông báo phân trang):** Người dùng xem được danh sách thông báo của chính mình sắp xếp mới nhất trước (`createdAt DESC, id DESC`), hỗ trợ **cursor-based pagination** (mặc định `size=20`, tối đa `50`) để tránh lệch/trùng dòng khi có thông báo mới chèn lên đầu.
- **FR-08 (Lọc Tất cả / Chưa đọc):** Hỗ trợ bộ lọc `filter=ALL` (mặc định) và `filter=UNREAD` trên dropdown thông báo.
- **FR-09 (Đếm số thông báo chưa đọc):** Cung cấp endpoint nhẹ trả về `unreadCount` chính xác cho badge trên `NavBar` (UI hiển thị số thực từ `1..99`, hiển thị `99+` khi `>= 100`, ẩn badge khi `0`).
- **FR-10 (Đánh dấu 1 thông báo đã đọc / chưa đọc):**
  - Click vào một thông báo tự động đánh dấu đã đọc (`PATCH /api/notifications/{id}/read`) và điều hướng đến đối tượng đích.
  - Hỗ trợ thao tác tường minh "Đánh dấu là đã đọc" / "Đánh dấu là chưa đọc" (`PATCH /api/notifications/{id}/unread`) trên từng item.
  - Thao tác đánh dấu đã đọc/chưa đọc phải **idempotent** (gọi lặp lại không gây lỗi hay làm âm `unreadCount`).
- **FR-11 (Đánh dấu tất cả đã đọc):** Hỗ trợ nút "Đánh dấu tất cả là đã đọc" (`POST /api/notifications/read-all`), chấp nhận tham số tùy chọn `before` (ISO-8601 timestamp của thông báo mới nhất đang hiển thị trên client) để **không vô tình đánh dấu đã đọc** một thông báo mới vừa tới trong tích tắc sau đó.
- **FR-12 (Hiển thị ngữ cảnh & Điều hướng):**
  - Mỗi thông báo hiển thị: avatar người thực hiện (`actor.avatarMediaId`), tên hiển thị (`actor.displayName`), icon loại thông báo/reaction, nội dung mô tả tiếng Việt, đoạn trích ngắn (`previewText` tối đa 120 ký tự nếu là comment/reply), thời gian tương đối (`getTimeAgo`), chấm xanh chưa đọc.
  - Khi click:
    - `FRIEND_REQUEST_RECEIVED` → điều hướng tới `/friends` (tab Lời mời kết bạn).
    - `FRIEND_REQUEST_ACCEPTED` → điều hướng tới `/profile/{actorId}`.
    - `POST_REACTED` / `POST_COMMENTED` → mở bài viết `postId` (và cuộn tới `commentId` nếu có).
    - `COMMENT_REPLIED` / `COMMENT_REACTED` → mở bài viết `postId` và làm nổi bật bình luận `commentId`.

#### C. Thông báo Realtime & Đồng bộ Đa tab

- **FR-13 (Đẩy thông báo realtime qua SSE):** Khi người nhận đang có kết nối SSE `GET /api/realtime/events`, thông báo mới được đẩy về trình duyệt ngay sau khi lưu DB thành công (`event: notification-created`), tự động chèn lên đầu danh sách (chống trùng theo `notification.id`) và cập nhật badge `unreadCount`.
- **FR-14 (Đồng bộ trạng thái đọc giữa nhiều tab):** Khi user đánh dấu đã đọc (1 item hoặc tất cả) ở Tab A, `notificationService` phát sự kiện `NOTIFICATION_STATE_CHANGED` tới `recipientId` để Tab B tự cập nhật trạng thái `isRead` và `unreadCount` mà không cần F5.
- **FR-15 (Phục hồi khi mất kết nối / Tab nền):** Khi SSE tái kết nối (`subscribeConnection`) hoặc tab chuyển từ ẩn sang hiển thị (`visibilitychange`), frontend tự đồng bộ lại `unreadCount` và làm mới đầu danh sách thông báo để không bỏ sót sự kiện xảy ra lúc offline (lưu ý `realtimeService.ts` hiện cấu hình `openWhenHidden: false`).

### 2.3. Yêu cầu Phi chức năng (Non-Functional Requirements)

| Hạng mục | Yêu cầu cụ thể |
| :--- | :--- |
| **Độ trễ (Latency)** | - End-to-end từ lúc commit nghiệp vụ (like/comment/friend request) tới khi client online nhận SSE `notification-created`: **P95 < 1.5s** (bao gồm outbox polling ≤ 500ms-1000ms + Kafka + DB write + Redis Pub/Sub).<br/>- `GET /api/notifications` (trang đầu 20 item): **P95 < 150ms**.<br/>- `GET /api/notifications/unread-count`: **P95 < 50ms**. |
| **Khả năng mở rộng (Scalability)** | - Gateway mở rộng ngang được `replicas >= 2` nhờ Redis Pub/Sub adapter cho `RealtimeEventHub`.<br/>- `notificationService` stateless, có thể scale nhiều instance theo số partition Kafka (`>= 3` partitions cho các topic notification). |
| **Độ tin cậy (Reliability)** | - **At-least-once delivery** từ producer đến `notificationService` qua Namastack Transactional Outbox + Kafka retry (3 lần, exponential backoff) + DLQ.<br/>- **Idempotent consumption** tuyệt đối qua unique constraint `(source_event_id, recipient_id)` tại MariaDB. |
| **Khả năng chịu lỗi (Resilience)** | - Nếu `notificationService` tạm ngừng, các thao tác gửi kết bạn/like/comment tại `userService`/`postService`/`commentService` **KHÔNG bị lỗi hay chậm lại** (hoàn toàn tách rời bất đồng bộ qua Outbox + Kafka).<br/>- Nếu `userService` chậm/lỗi khi hydrate `actorDisplayName`/`avatar`, `notificationService` fallback về tên dự phòng (`"Người dùng Fakebook"`) và `avatarMediaId: null` thay vì trả HTTP 500. |
| **Truy vết (Observability)** | - Propagate W3C `traceparent` qua Namastack Outbox → Kafka header → `notificationService` → Zipkin.<br/>- Expose Prometheus metrics (`/management/prometheus`): số notification tạo theo loại, số event bỏ qua (self-action/dedup), độ trễ consumer, số kết nối SSE active tại Gateway. |
| **Lưu trữ & Dọn dẹp (Retention)** | - Thông báo cũ hơn **90 ngày** (hoặc vượt quá giới hạn lưu trữ mềm, ví dụ 1.000 thông báo đã đọc cũ nhất/user) có thể được dọn bằng scheduled cleanup job (tắt mặc định ở dev, bật theo cấu hình prod). |

---

## 3. Tiêu chí Nghiệm thu (Success Criteria / Acceptance Criteria)

Hệ thống được xem là hoàn thành V1 khi **tất cả** các tiêu chí kiểm thử cụ thể dưới đây đạt:

1. **AC-01 — Lời mời kết bạn:** User A gửi lời mời kết bạn cho User B → trong vòng `< 2s`, User B đang mở ứng dụng thấy badge tăng `+1`, xuất hiện item *"A đã gửi cho bạn lời mời kết bạn"* trạng thái chưa đọc trong dropdown; tải lại trang (F5) thông báo vẫn tồn tại và giữ nguyên trạng thái chưa đọc.
2. **AC-02 — Chấp nhận kết bạn:** User B chấp nhận lời mời của User A → trong vòng `< 2s`, User A nhận thông báo realtime *"B đã chấp nhận lời mời kết bạn của bạn"* chưa đọc; User B **không** nhận thông báo cho hành động tự mình chấp nhận.
3. **AC-03 — Tương tác bài viết & chống tự thông báo/spam:**
   - User A thả `LOVE` bài viết của User B → User B nhận 1 thông báo `POST_REACTED` với `reactionType = LOVE`.
   - User B tự thả `LIKE` bài viết của chính mình → **0** thông báo được tạo.
   - User A đổi `LOVE` → `HAHA` trên cùng bài viết → không tạo thêm dòng thông báo mới; bản ghi cũ cập nhật `reactionType = HAHA`; `unreadCount` không tăng thêm.
   - User A gỡ reaction (`DELETE`) → **0** thông báo mới được tạo.
4. **AC-04 — Bình luận & Phản hồi không bị trùng lặp:**
   - User A bình luận bài viết của User B → User B nhận 1 `POST_COMMENTED` kèm trích đoạn nội dung.
   - User C trả lời bình luận của User A trên bài viết của User B (3 người khác nhau) → User A nhận 1 `COMMENT_REPLIED`, User B nhận 1 `POST_COMMENTED`.
   - User C trả lời bình luận của User B trên chính bài viết của User B → User B chỉ nhận **duy nhất 1** thông báo `COMMENT_REPLIED` (không bị đúp 2 thông báo).
   - User A tự trả lời bình luận của chính mình trên bài viết của chính mình → **0** thông báo được tạo.
5. **AC-05 — Tương tác bình luận (Backend + Event):** Gọi `POST /services/commentservice/api/comment-reactions/toggle` bởi User A lên bình luận của User C → phát event lên Kafka và tạo 1 thông báo `COMMENT_REACTED` cho User C (bỏ qua nếu `A == C` hoặc toggle tháo reaction).
6. **AC-06 — Đọc / Chưa đọc & Đa tab:**
   - `PATCH /api/notifications/{id}/read` chuyển `isRead: true`, ghi `readAt`, giảm `unreadCount` đi 1; gọi lặp lại lần 2 trả `200 OK` và `unreadCount` không giảm thêm.
   - `PATCH /api/notifications/{id}/unread` chuyển `isRead: false`, xóa `readAt`, tăng `unreadCount` lên 1.
   - `POST /api/notifications/read-all?before=<ts>` chỉ đánh dấu đã đọc các thông báo có `createdAt <= ts`; thông báo tạo sau `<ts>` vẫn giữ `isRead: false`.
   - Đánh dấu đã đọc trên Tab 1 → Tab 2 của cùng user tự cập nhật badge & trạng thái item trong `< 2s` qua SSE.
7. **AC-07 — Idempotency Kafka & Chịu lỗi:** Gửi lặp lại cùng 1 Kafka message (cùng `eventId`) 3 lần vào consumer của `notificationService` → chỉ tồn tại **1** bản ghi trong DB cho mỗi cặp `(source_event_id, recipient_id)`, không có exception đẩy sang DLQ. Message sai định dạng/thiếu trường bắt buộc được retry 3 lần và đẩy sang DLQ tương ứng mà không làm nghẽn partition.
8. **AC-08 — Multi-pod SSE Cross-Pod Delivery:** Chạy 2 instance Gateway (Integration Test với Testcontainers Kafka + Redis) — Client B giữ SSE ở Gateway Pod 1, Kafka consumer xử lý message ở Gateway Pod 2 → Client B tại Pod 1 vẫn nhận đủ sự kiện `notification-created` trong `< 500ms`.
9. **AC-09 — Bảo mật & Cách ly dữ liệu:**
   - User C không thể đọc hoặc đánh dấu đã đọc thông báo thuộc về User B (`404 Not Found`), cũng không bao giờ nhận SSE `notification-created` của User B.
   - Token `ROLE_INTERNAL` gọi `/services/notificationservice/api/notifications` bị từ chối (`403 INTERNAL_ONLY`).
   - Tài khoản bị suspend/revoke token bị chặn ở cả REST API (`AccountAccessFilter` → `403`) và bị ngắt kết nối SSE ngay lập tức (`RealtimeResource`).
   - Click thông báo dẫn tới bài viết đã bị xóa hoặc đổi sang `PRIVATE` → hiển thị thông báo thân thiện, không lộ nội dung bài viết và không crash UI.
10. **AC-10 — Không phá vỡ chức năng hiện có:** Toàn bộ test hiện có của `gateway`, `userService`, `postService`, `commentService`, `feedService` và luồng realtime cập nhật reaction count / comment list / presence vẫn pass.

---

## 4. Kiến trúc Hệ thống (System Architecture)

### 4.1. Quyết định Kiến trúc Cốt lõi

1. **Dịch vụ mới `notificationService` (Port `8087`, Consul ID `notificationservice`):**
   - Tuân thủ **ADR-001 (Database-per-Service)**, tách riêng schema `notification_service` để lưu lượng ghi/đọc notification không tranh chấp tài nguyên DB hay connection pool với `user_service` (vốn phục vụ auth/profile/friend graph nóng).
   - Giữ `gateway` thuần reactive proxy + SSE fan-out, không nhúng business entity JPA/R2DBC notification vào Gateway.
2. **Event-Driven Outbox Hai chặng (Domain → Persist → Realtime Push):**
   - **Chặng 1 (Domain → Persistence):** `userService`, `postService`, `commentService` ghi Outbox cùng transaction nghiệp vụ → Kafka domain topics → `notificationService` tiêu thụ, lọc nghiệp vụ, chống trùng, lưu MariaDB `notification_service`.
   - **Chặng 2 (Persistence → Realtime Push):** Trong **cùng transaction DB** khi lưu hoặc đổi trạng thái đọc notification, `notificationService` ghi vào Outbox của mình → phát lên topic `notification-realtime-events` → `gateway` tiêu thụ → phát qua **Redis Pub/Sub (`fakebook:realtime:events`)** → mọi Gateway pod đẩy SSE về đúng kết nối của `recipientId`.
3. **Actor Profile Hydration (Giải quyết dữ liệu hiển thị người thực hiện):**
   - `notification_service` chỉ lưu `actor_id` (UUID — tuân thủ tuyệt đối quy tắc không FK chéo service).
   - Khi trả REST API hoặc dựng payload SSE realtime, `notificationService` batch-lookup thông tin `{id, displayName, username, avatarMediaId}` qua `UserServiceClient` (`POST /api/internal/user-profiles/batch` sử dụng OAuth2 `client_credentials` client `internal`), có lớp **Redis cache (`notif:actor:{userId}`, TTL 5 phút)** và fallback duyên dáng khi `userService` tạm gián đoạn.

### 4.2. Sơ đồ Kiến trúc Tổng thể

```mermaid
flowchart LR
    SPA["React 19 SPA<br/>NavBar + NotificationsDropdown<br/>RealtimeProvider (SSE)"]
    Nginx["Nginx TLS Proxy<br/>/api/realtime/ (buffering off)"]
    GW1["Gateway Pod 1 (:8080)<br/>WebFlux + TokenRelay + SSE"]
    GW2["Gateway Pod 2 (:8080)<br/>WebFlux + TokenRelay + SSE"]
    RedisPubSub[("Redis (:6379)<br/>Pub/Sub: fakebook:realtime:events<br/>Cache: notif:actor / notif:unread")]

    UserSvc["User Service (:8082)<br/>FriendRequest + Outbox"]
    PostSvc["Post Service (:8083)<br/>PostReaction + Outbox"]
    CommentSvc["Comment Service (:8085)<br/>Comment + CommentReaction + Outbox"]
    NotifSvc["Notification Service (:8087)<br/>Consumers + REST API + Outbox"]

    Kafka[["Apache Kafka KRaft (:9092)"]]
    MariaNotif[("MariaDB<br/>notification_service")]

    SPA -->|"REST Bearer JWT & SSE"| Nginx
    Nginx --> GW1
    Nginx --> GW2

    GW1 -->|"/services/notificationservice/**"| NotifSvc
    GW2 -->|"/services/notificationservice/**"| NotifSvc

    UserSvc -->|"friend-request-events"| Kafka
    PostSvc -->|"post-reaction-events"| Kafka
    CommentSvc -->|"comment-events<br/>comment-reaction-events"| Kafka

    Kafka -->|"Groups: notification-service-*"| NotifSvc
    NotifSvc --> MariaNotif
    NotifSvc <-->|"Actor & Unread Cache"| RedisPubSub
    NotifSvc -->|"Internal Batch Profile (ROLE_INTERNAL)"| UserSvc

    NotifSvc -->|"notification-realtime-events"| Kafka
    Kafka -->|"Group: gateway-notifications"| GW1
    Kafka -->|"Group: gateway-notifications"| GW2

    GW1 <-->|"Publish / Subscribe"| RedisPubSub
    GW2 <-->|"Publish / Subscribe"| RedisPubSub
```

### 4.3. Luồng tuần tự End-to-End (Tạo thông báo & Đẩy SSE Đa Pod)

```mermaid
sequenceDiagram
    autonumber
    actor Actor as User A (Người tương tác)
    participant Producer as Post/Comment/User Service
    participant DB_Prod as MariaDB (Producer DB)
    participant Kafka as Apache Kafka
    participant NotifSvc as Notification Service (:8087)
    participant DB_Notif as MariaDB (notification_service)
    participant UserSvc as User Service (:8082)
    participant GW2 as Gateway Pod 2
    participant Redis as Redis Pub/Sub
    participant GW1 as Gateway Pod 1
    actor Recipient as User B (SSE đang neo ở Pod 1)

    Actor->>Producer: Thả cảm xúc / Bình luận / Kết bạn
    Producer->>DB_Prod: TX: Lưu entity + Lưu outbox_record
    DB_Prod-->>Producer: Commit OK
    Producer-->>Actor: 200/201 OK (không chờ Notification)

    Producer->>Kafka: Namastack Outbox publish domain event (traceparent)
    Kafka->>NotifSvc: Consume event (group: notification-service-*)
    NotifSvc->>NotifSvc: Validate + Lọc self-action + Tính recipient(s)
    NotifSvc->>DB_Notif: TX: Insert/Upsert notifications (UK source_event_id, recipient_id) + Insert outbox_record
    DB_Notif-->>NotifSvc: Commit OK
    NotifSvc->>Redis: Invalidate/Incr notif:unread:{recipientId}
    NotifSvc->>UserSvc: Batch get actor profile (nếu Redis cache miss)
    NotifSvc->>Kafka: Outbox publish NOTIFICATION_CREATED -> notification-realtime-events

    Kafka->>GW2: Consume notification-realtime-events (group: gateway-notifications)
    GW2->>Redis: PUBLISH fakebook:realtime:events (RealtimeEvent với recipientId=B)
    par Fan-out tới tất cả Gateway pods
        Redis-->>GW1: Message từ channel
        Redis-->>GW2: Message từ channel
    end
    GW1->>GW1: Filter recipientId == B & kiểm tra AccountDirectory.community(B)
    GW1-->>Recipient: SSE event: notification-created (JSON payload)
    Recipient->>Recipient: Cập nhật badge + chèn item vào NotificationsDropdown
```

### 4.4. Luồng Đồng bộ Đọc/Chưa đọc & Tái kết nối SSE

```mermaid
sequenceDiagram
    autonumber
    actor Tab1 as User B (Tab 1)
    actor Tab2 as User B (Tab 2)
    participant GW as API Gateway (:8080)
    participant NotifSvc as Notification Service (:8087)
    participant DB as MariaDB (notification_service)
    participant Kafka as Kafka + Redis Pub/Sub

    Tab1->>GW: PATCH /services/notificationservice/api/notifications/{id}/read
    GW->>NotifSvc: Forward + TokenRelay (JWT sub=B)
    NotifSvc->>DB: TX: UPDATE notifications SET is_read=true, read_at=NOW() WHERE id=? AND recipient_id=B + Outbox NOTIFICATION_STATE_CHANGED
    DB-->>NotifSvc: Commit OK
    NotifSvc-->>Tab1: 200 OK { notification, unreadCount }

    NotifSvc->>Kafka: Outbox -> notification-realtime-events -> Redis Pub/Sub -> GW
    GW-->>Tab1: SSE event: notification-state-changed
    GW-->>Tab2: SSE event: notification-state-changed (cập nhật badge & item ngay lập tức)

    Note over Tab1,GW: Khi mất mạng rồi kết nối lại SSE (hoặc mở lại tab nền)
    Tab1->>GW: GET /api/realtime/events (onopen)
    Tab1->>GW: GET /services/notificationservice/api/notifications/unread-count
    Tab1->>GW: GET /services/notificationservice/api/notifications?size=20
```

---

## 5. Đặc tả API & Hợp đồng SSE (REST API & Realtime Contract)

Toàn bộ REST API của `notificationService` đi qua Gateway theo prefix chuẩn Consul Discovery Locator:
**Base path qua Gateway:** `/services/notificationservice/api/notifications`  
**Auth bắt buộc:** `Authorization: Bearer <Keycloak JWT>` (mọi endpoint trả `401` nếu thiếu/hết hạn token, `403` nếu tài khoản bị suspend hoặc dùng token `ROLE_INTERNAL`).

### 5.1. Danh sách REST Endpoints

| Method | Path (tại `notificationService`) | Mục đích | Query / Body | Response |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/notifications` | Lấy danh sách thông báo của user hiện tại (cursor pagination) | `filter=ALL\|UNREAD` (default `ALL`)<br/>`cursor=<opaque-base64>` (optional)<br/>`size=20` (min `1`, max `50`) | `200 OK` `NotificationPageDTO` |
| `GET` | `/api/notifications/unread-count` | Lấy tổng số thông báo chưa đọc | — | `200 OK` `{ "unreadCount": 12 }` |
| `PATCH` | `/api/notifications/{id}/read` | Đánh dấu 1 thông báo là đã đọc (idempotent) | Path `id` (UUID) | `200 OK` `NotificationActionResponseDTO` |
| `PATCH` | `/api/notifications/{id}/unread` | Đánh dấu 1 thông báo là chưa đọc (idempotent) | Path `id` (UUID) | `200 OK` `NotificationActionResponseDTO` |
| `POST` | `/api/notifications/read-all` | Đánh dấu tất cả thông báo (tới mốc `before`) là đã đọc | Optional JSON body `{ "before": "2026-12-02T07:30:00Z" }` | `200 OK` `{ "updatedCount": 12, "unreadCount": 0 }` |

#### Internal Endpoint bổ sung tại `userService` (phục vụ actor hydration)
| Method | Path (tại `userService`) | Quyền | Request / Response |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/internal/user-profiles/batch` | `ROLE_INTERNAL` | Body: `{ "userIds": ["uuid1", ...] }` (tối đa 50 IDs)<br/>Response: `200 OK` danh sách `{ "id", "username", "displayName", "avatarMediaId" }` |

### 5.2. Chi tiết Payload JSON

#### `GET /api/notifications?filter=ALL&size=20` — Response `200 OK`
```json
{
  "items": [
    {
      "id": "8e3b9f12-3c4a-4b5d-9e6f-1a2b3c4d5e6f",
      "type": "COMMENT_REPLIED",
      "actor": {
        "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
        "username": "minh.nguyen",
        "displayName": "Minh Nguyễn",
        "avatarMediaId": "f9e8d7c6-b5a4-3210-fedc-ba9876543210"
      },
      "target": {
        "entityType": "COMMENT",
        "entityId": "11111111-2222-3333-4444-555555555555",
        "postId": "c7a8b9e0-1234-5678-9abc-def012345678",
        "commentId": "11111111-2222-3333-4444-555555555555",
        "friendRequestId": null
      },
      "reactionType": null,
      "previewText": "Ý tưởng này hay quá, triển khai ngay thôi!",
      "read": false,
      "readAt": null,
      "createdAt": "2026-12-02T07:20:15.123Z",
      "updatedAt": "2026-12-02T07:20:15.123Z"
    }
  ],
  "nextCursor": "MjAyNi0xMi0wMlQwNzoyMDoxNS4xMjNaXzhlaWQuLi4=",
  "hasMore": true,
  "unreadCount": 4
}
```
> **Quy ước `cursor`:** Base64URL của `<createdAtEpochMicros>:<notificationUuid>` (keyset pagination trên `(created_at, id)`). Server giải mã và kiểm tra hợp lệ; nếu `cursor` sai định dạng trả `400 Bad Request` (`INVALID_CURSOR`).

#### `PATCH /api/notifications/{id}/read` — Response `200 OK`
```json
{
  "notification": {
    "id": "8e3b9f12-3c4a-4b5d-9e6f-1a2b3c4d5e6f",
    "read": true,
    "readAt": "2026-12-02T07:25:00.456Z"
  },
  "unreadCount": 3
}
```

#### Mã lỗi chuẩn RFC 7807 (`application/problem+json`)
| HTTP Status | `code` / `errorKey` | Khi nào xảy ra |
| :--- | :--- | :--- |
| `400 Bad Request` | `INVALID_CURSOR` / `INVALID_PARAMETER` | `size < 1`, `size > 50`, `cursor` hỏng, `filter` không thuộc `ALL\|UNREAD`, UUID sai định dạng. |
| `401 Unauthorized` | — | Thiếu JWT hoặc JWT hết hạn/chữ ký không hợp lệ. |
| `403 Forbidden` | `ACCOUNT_SUSPENDED`, `TOKEN_REVOKED`, `INTERNAL_ONLY` | Tài khoản bị khóa, token đã bị thu hồi, hoặc gọi bằng token `ROLE_INTERNAL`. |
| `404 Not Found` | `NOTIFICATION_NOT_FOUND` | Không tìm thấy `id` hoặc `notification.recipientId != currentUserId` (trả `404` thống nhất để tránh lộ sự tồn tại của UUID người khác). |
| `503 Service Unavailable` | `ACCOUNT_STATE_UNAVAILABLE` | Không thể kiểm tra trạng thái tài khoản từ `userService` (`AccountAccessFilter` fail-closed). |

### 5.3. Hợp đồng SSE trên Gateway (`GET /api/realtime/events`)

Giữ nguyên 3 SSE event cũ (`post-reaction-changed`, `comment-changed`, `friend-request-created`) để bảo đảm tương thích ngược; bổ sung 2 SSE event mới **bắt buộc có `recipientId != null`**:

1. **Event `notification-created`** (khi có thông báo mới hoặc thông báo reaction được cập nhật loại cảm xúc):
```text
id: 9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d
event: notification-created
data: {"eventId":"9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d","eventType":"NOTIFICATION_CREATED","recipientId":"b2c3d4e5-...","occurredAt":"2026-12-02T07:20:15.400Z","notification":{"id":"8e3b9f12-...","type":"POST_REACTED","actor":{"id":"a1b2c3d4-...","username":"minh.nguyen","displayName":"Minh Nguyễn","avatarMediaId":"f9e8d7c6-..."},"target":{"entityType":"POST","entityId":"c7a8b9e0-...","postId":"c7a8b9e0-...","commentId":null,"friendRequestId":null},"reactionType":"LOVE","previewText":null,"read":false,"readAt":null,"createdAt":"2026-12-02T07:20:15.123Z","updatedAt":"2026-12-02T07:20:15.123Z"},"unreadCount":5}
```

2. **Event `notification-state-changed`** (đồng bộ đa tab khi đánh dấu đã đọc / chưa đọc / đọc tất cả):
```text
id: 7a2c8e11-4d5e-4f6a-8b9c-0d1e2f3a4b5c
event: notification-state-changed
data: {"eventId":"7a2c8e11-4d5e-4f6a-8b9c-0d1e2f3a4b5c","eventType":"NOTIFICATION_STATE_CHANGED","recipientId":"b2c3d4e5-...","occurredAt":"2026-12-02T07:25:00.500Z","action":"MARK_READ","notificationId":"8e3b9f12-...","readAt":"2026-12-02T07:25:00.456Z","before":null,"unreadCount":4}
```
> Giá trị `action`: `"MARK_READ"` | `"MARK_UNREAD"` | `"MARK_ALL_READ"`.

---

## 6. Đặc tả Kafka Events & Namastack Outbox

### 6.1. Danh mục Kafka Topics, Partition Key, Consumer Groups & DLQ

| Topic | Trạng thái | Producer | Partition Key | Consumer(s) & Group | DLQ | Retry Policy |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- |
| `friend-request-events` | Hiện có (mở rộng event type) | `userService` (Outbox) | `friend-request-{requestId}` | 1. `gateway` (group `gateway` — cập nhật bỏ qua event khác `FRIEND_REQUEST_CREATED`)<br/>2. `notificationService` (group `notification-service-friend-requests`) | `friend-request-events-notification-dlt` | 3 attempts, 1s × 2.0 |
| `post-reaction-events` | Hiện có (bổ sung trường additive) | `postService` (Outbox) | `post-reaction-{postId}` | 1. `gateway` (group `gateway` — giữ nguyên)<br/>2. `notificationService` (group `notification-service-post-reactions`) | `post-reaction-events-notification-dlt` | 3 attempts, 1s × 2.0 |
| `comment-events` | Hiện có (bổ sung trường additive) | `commentService` (Outbox) | `comment-changed-{postId}` | 1. `gateway` (group `gateway` — giữ nguyên)<br/>2. `notificationService` (group `notification-service-comments`) | `comment-events-notification-dlt` | 3 attempts, 1s × 2.0 |
| `comment-reaction-events` | **Mới** | `commentService` (Outbox + thêm `OutboxKafkaRoutingConfiguration`) | `comment-reaction-{commentId}` | `notificationService` (group `notification-service-comment-reactions`) | `comment-reaction-events-notification-dlt` | 3 attempts, 1s × 2.0 |
| `notification-realtime-events` | **Mới** | `notificationService` (Outbox) | `notification-recipient-{recipientId}` | `gateway` (group `gateway-notifications`) | `notification-realtime-events-gateway-dlt` | 3 attempts, 1s × 2.0 |

> **Lưu ý quan trọng về tương thích ngược:**
> - `gateway/src/main/java/com/minh/fakebook/gateway/broker/FriendRequestEventConsumerConfiguration.java` hiện throw `IllegalArgumentException` nếu `eventType != "FRIEND_REQUEST_CREATED"`. Trước khi `userService` bắt đầu phát `FRIEND_REQUEST_ACCEPTED` lên `friend-request-events`, cần cập nhật consumer này bỏ qua (no-op) các event type không thuộc phạm vi toast cũ (hoặc tách sang `notification-realtime-events`).
> - Tách `comment-reaction-events` thành topic riêng để tránh xung đột với `CommentEventConsumerConfiguration` của Gateway (vốn chỉ chấp nhận `COMMENT_CHANGED`).
> - Tất cả producer sử dụng **Namastack Outbox (`1.1.0`)** ghi cùng transaction JPA (`BEFORE_COMMIT` hoặc trực tiếp trong `@Transactional`), tự động đính kèm header W3C `traceparent` qua `OutboxKafkaRoutingConfiguration`.

### 6.2. Schema chi tiết các Event Envelope

Mọi event đều tuân thủ chuẩn `EventEnvelope`: `{ eventId (UUID), eventType, eventVersion, timestamp (ISO-8601 UTC), data }`.

#### 1) `FRIEND_REQUEST_CREATED` (đã có trên `friend-request-events` — giữ nguyên)
```json
{
  "eventId": "f1a2b3c4-1111-4222-8333-444455556666",
  "eventType": "FRIEND_REQUEST_CREATED",
  "eventVersion": 1,
  "timestamp": "2026-12-02T07:10:00Z",
  "data": {
    "requestId": "req-uuid",
    "senderId": "user-a-uuid",
    "receiverId": "user-b-uuid"
  }
}
```

#### 2) `FRIEND_REQUEST_ACCEPTED` (mới trên `friend-request-events` — phát trong `FriendRequestService.acceptFriendRequest`)
```json
{
  "eventId": "f2a2b3c4-1111-4222-8333-444455556666",
  "eventType": "FRIEND_REQUEST_ACCEPTED",
  "eventVersion": 1,
  "timestamp": "2026-12-02T07:12:00Z",
  "data": {
    "requestId": "req-uuid",
    "senderId": "user-a-uuid",
    "receiverId": "user-b-uuid",
    "accepterId": "user-b-uuid"
  }
}
```
> Người nhận thông báo là `senderId` (User A), người thực hiện là `accepterId` (User B). `FriendshipUpdatedEvent` trên `friendship-events` giữ nguyên không đổi để không ảnh hưởng `feedService` và `gateway` presence.

#### 3) `POST_REACTION_CHANGED` (mở rộng additive trên `post-reaction-events` — `PostReactionService`)
```json
{
  "eventId": "r1a2b3c4-1111-4222-8333-444455556666",
  "eventType": "POST_REACTION_CHANGED",
  "eventVersion": 1,
  "timestamp": "2026-12-02T07:15:00Z",
  "data": {
    "postId": "post-uuid",
    "action": "SET",
    "occurredAt": "2026-12-02T07:15:00Z",
    "actorUserId": "user-a-uuid",
    "postAuthorId": "user-b-uuid",
    "reactionType": "LOVE",
    "previousReactionType": null
  }
}
```
> Các trường cũ (`postId`, `action`, `occurredAt`) giữ nguyên. Trường mới (`actorUserId`, `postAuthorId`, `reactionType`, `previousReactionType`) mang tính additive; `ReactionEventConsumerConfiguration` của Gateway dùng `Map<String, Object>` nên hoàn toàn tương thích ngược.

#### 4) `COMMENT_CHANGED` (mở rộng additive trên `comment-events` — `CommentService`)
```json
{
  "eventId": "c1a2b3c4-1111-4222-8333-444455556666",
  "eventType": "COMMENT_CHANGED",
  "eventVersion": 1,
  "timestamp": "2026-12-02T07:20:15Z",
  "data": {
    "postId": "post-uuid",
    "action": "CREATED",
    "occurredAt": "2026-12-02T07:20:15Z",
    "commentId": "comment-uuid",
    "actorUserId": "user-a-uuid",
    "postAuthorId": "user-b-uuid",
    "parentCommentId": "parent-comment-uuid-or-null",
    "parentCommentAuthorId": "user-c-uuid-or-null",
    "contentPreview": "Ý tưởng này hay quá, triển khai ngay thôi!"
  }
}
```
> `postAuthorId` lấy trực tiếp từ `PostCache` (đã được resolve trong `validatePostAccess(postId, authorId)` khi tạo comment/reply — không phát sinh thêm network call!). `contentPreview` được chuẩn hóa plain-text và cắt tối đa 120 ký tự ngay tại producer.

#### 5) `COMMENT_REACTION_CHANGED` (mới trên `comment-reaction-events` — `CommentReactionService.toggleReaction`)
```json
{
  "eventId": "cr1a2b3c4-1111-4222-8333-444455556666",
  "eventType": "COMMENT_REACTION_CHANGED",
  "eventVersion": 1,
  "timestamp": "2026-12-02T07:22:00Z",
  "data": {
    "commentId": "comment-uuid",
    "postId": "post-uuid",
    "action": "SET",
    "actorUserId": "user-a-uuid",
    "commentAuthorId": "user-c-uuid",
    "reactionType": "LIKE",
    "previousReactionType": null,
    "occurredAt": "2026-12-02T07:22:00Z"
  }
}
```

#### 6) `NOTIFICATION_CREATED` & `NOTIFICATION_STATE_CHANGED` (mới trên `notification-realtime-events` — `notificationService`)
Cấu trúc payload đồng nhất với phần 5.3 (Hợp đồng SSE), đóng gói trong `EventEnvelope` và route theo `record_key = "notification-recipient-" + recipientId` để giữ thứ tự sự kiện theo từng người nhận.

---

## 7. Đặc tả Cơ sở Dữ liệu & Redis (Database & Cache Design)

### 7.1. MariaDB Schema: `notification_service`

Tuân thủ quy ước Liquibase của Fakebook (`${uuidType}` = `varchar(36)`, `${datetimeType}` = `datetime(6)` lưu UTC, charset `utf8mb4`, collation `utf8mb4_unicode_ci`).

#### Bảng 1: `notifications`

| Cột | Kiểu dữ liệu (MariaDB / Liquibase) | Nullable | Mặc định | Mô tả |
| :--- | :--- | :---: | :---: | :--- |
| `id` | `varchar(36)` (`${uuidType}`) **PK** | `NOT NULL` | — | UUID thông báo (sinh tại ứng dụng) |
| `recipient_id` | `varchar(36)` (`${uuidType}`) | `NOT NULL` | — | Keycloak User UUID người nhận |
| `actor_id` | `varchar(36)` (`${uuidType}`) | `NOT NULL` | — | Keycloak User UUID người tạo hành động |
| `type` | `varchar(40)` | `NOT NULL` | — | `FRIEND_REQUEST_RECEIVED`, `FRIEND_REQUEST_ACCEPTED`, `POST_REACTED`, `POST_COMMENTED`, `COMMENT_REPLIED`, `COMMENT_REACTED` |
| `entity_type` | `varchar(30)` | `NOT NULL` | — | `FRIEND_REQUEST`, `FRIENDSHIP`, `POST`, `COMMENT` |
| `entity_id` | `varchar(36)` (`${uuidType}`) | `NOT NULL` | — | UUID thực thể chính (`friendRequestId`, `postId`, hoặc `commentId`) |
| `post_id` | `varchar(36)` (`${uuidType}`) | `NULL` | `NULL` | UUID bài viết (có giá trị với `POST_REACTED`, `POST_COMMENTED`, `COMMENT_REPLIED`, `COMMENT_REACTED`) |
| `comment_id` | `varchar(36)` (`${uuidType}`) | `NULL` | `NULL` | UUID bình luận (có giá trị với `POST_COMMENTED`, `COMMENT_REPLIED`, `COMMENT_REACTED`) |
| `friend_request_id` | `varchar(36)` (`${uuidType}`) | `NULL` | `NULL` | UUID lời mời kết bạn (có giá trị với `FRIEND_REQUEST_RECEIVED`, `FRIEND_REQUEST_ACCEPTED`) |
| `reaction_type` | `varchar(20)` | `NULL` | `NULL` | `LIKE`, `LOVE`, `HAHA`, `WOW`, `SAD`, `ANGRY` |
| `preview_text` | `varchar(255)` | `NULL` | `NULL` | Trích đoạn plain-text đã cắt ≤ 120 ký tự (bình luận/phản hồi) |
| `source_event_id` | `varchar(36)` (`${uuidType}`) | `NOT NULL` | — | `eventId` từ Kafka envelope để đảm bảo idempotency |
| `dedup_key` | `varchar(160)` | `NULL` | `NULL` | Khóa chống spam khi đổi reaction (vd `POST_REACTED:{postId}:{actorId}`) |
| `is_read` | `boolean` (`bit(1)`) | `NOT NULL` | `false` | Trạng thái đã đọc (`false` = chưa đọc, `true` = đã đọc) |
| `read_at` | `datetime(6)` (`${datetimeType}`) | `NULL` | `NULL` | Thời điểm đánh dấu đã đọc (UTC) |
| `created_at` | `datetime(6)` (`${datetimeType}`) | `NOT NULL` | — | Thời điểm phát sinh thông báo (UTC) |
| `updated_at` | `datetime(6)` (`${datetimeType}`) | `NOT NULL` | — | Thời điểm cập nhật gần nhất (UTC) |

#### Constraints & Indexes trên `notifications`

```sql
-- 1. Idempotency cho Kafka at-least-once (1 reply event có thể tạo tối đa 2 dòng cho 2 recipient khác nhau)
ALTER TABLE notifications
  ADD CONSTRAINT uk_notifications_source_event_recipient
  UNIQUE (source_event_id, recipient_id);

-- 2. Chống spam khi 1 actor đổi reaction nhiều lần trên cùng 1 post/comment
--    (MariaDB cho phép nhiều NULL trong UNIQUE index nên chỉ áp dụng cho các dòng có dedup_key != NULL)
ALTER TABLE notifications
  ADD CONSTRAINT uk_notifications_recipient_dedup
  UNIQUE (recipient_id, dedup_key);

-- 3. Keyset pagination cho bộ lọc ALL: WHERE recipient_id = ? ORDER BY created_at DESC, id DESC
CREATE INDEX idx_notifications_recipient_created
  ON notifications (recipient_id, created_at DESC, id DESC);

-- 4. Bộ lọc UNREAD + đếm unreadCount + mark-all-read theo mốc before
CREATE INDEX idx_notifications_recipient_read_created
  ON notifications (recipient_id, is_read, created_at DESC, id DESC);

-- 5. Hỗ trợ dọn dẹp theo chính sách retention (created_at < cutoff)
CREATE INDEX idx_notifications_created_at
  ON notifications (created_at);
```

#### Bảng 2–4: Namastack Outbox (`outbox_record`, `outbox_instance`, `outbox_partition`)
Sao chép y nguyên chuẩn Liquibase changelog `20260915000001_added_outbox_record.xml` đang dùng ở `userService`, `postService`, `commentService`.

### 7.2. Cấu trúc Redis Keys & Pub/Sub Channels

| Key / Channel | Kiểu | TTL | Chủ sở hữu | Mục đích |
| :--- | :---: | :---: | :--- | :--- |
| `fakebook:realtime:events` | Pub/Sub Channel | N/A | `gateway` | Fan-out `RealtimeEvent` giữa tất cả Gateway pods cho SSE multi-pod. |
| `notif:unread:{recipientId}` | String (Long) | `5m` | `notificationService` | Cache đếm số thông báo chưa đọc; xóa/cập nhật sau khi commit DB; MariaDB luôn là nguồn chuẩn khi cache miss hoặc Redis lỗi. |
| `notif:actor:{userId}` | String (JSON) | `5m` | `notificationService` | Cache `{id, username, displayName, avatarMediaId}` lấy từ `userService` để tránh gọi Feign lặp lại. |

### 7.3. Hạ tầng DB cần bổ sung khi triển khai
- Thêm `CREATE DATABASE IF NOT EXISTS notification_service` và user `notification_user` trong `infrastructure/mariadb/init/01-create-databases.sh` và `infrastructure/mariadb/rds-bootstrap.sql` (kèm `REQUIRE SSL` cho staging/RDS).

---

## 8. Đặc tả Bảo mật & Quyền riêng tư (Security & Privacy)

1. **Xác thực JWT & Phân tách Token nội bộ:**
   - `notificationService` cấu hình OAuth2 Resource Server với Keycloak Issuer URI (`${FAKEBOOK_OIDC_ISSUER_URI}`) và `AudienceValidator` (`account`, `api://default`) giống hệt `postService`/`commentService`.
   - Áp dụng `SecurityConfiguration.businessAccess`:
     - `/api/notifications/**` **chỉ cho phép user JWT thông thường**, chặn hoàn toàn anonymous và chặn `ROLE_INTERNAL` (`403 INTERNAL_ONLY`).
     - `/api/internal/**` (nếu có) chỉ cho phép `ROLE_INTERNAL`; `/api/admin/**` và `/v3/api-docs/**` chỉ cho phép `ROLE_ADMIN`.
     - `/management/health/**`, `/management/info`, `/management/prometheus` tuân thủ chính sách hiện có.
2. **Kiểm soát tài khoản bị khóa / Thu hồi Token (Suspension & Revocation):**
   - Tích hợp `AccountAccessFilter` (sau `BearerTokenAuthenticationFilter`, fail-closed `503 ACCOUNT_STATE_UNAVAILABLE` nếu không kiểm tra được) vào `notificationService`, đồng bộ cơ chế với `userService`/`postService`/`commentService`.
   - Tại Gateway, `RealtimeResource.java` giữ nguyên kiểm tra `directory.community(jwt.getSubject(), jwt.getIssuedAt())` trên mỗi SSE frame (bao gồm `notification-created` và `notification-state-changed`) để chấm dứt stream ngay khi tài khoản bị suspend hoặc token bị thu hồi.
3. **Chống IDOR & Cách ly người nhận tuyệt đối:**
   - **REST API:** `recipientId` luôn trích xuất duy nhất từ `jwt.getSubject()`. Không bao giờ nhận `recipientId` từ query param hay body. Mọi truy vấn `PATCH /{id}/read` và `/{id}/unread` bắt buộc lọc `WHERE id = :id AND recipient_id = :currentUserId`; không khớp trả `404 Not Found` (không phân biệt "không tồn tại" vs "của người khác").
   - **SSE Stream:** Tại `RealtimeResource.java`, bắt buộc kiểm tra phân loại sự kiện: mọi sự kiện có `eventType` bắt đầu bằng `NOTIFICATION_` **PHẢI có `recipientId != null` và `currentUserId.equals(event.recipientId())`**. Tuyệt đối không rơi vào nhánh broadcast (`recipientId == null`).
4. **Ngăn rò rỉ dữ liệu quyền riêng tư (Privacy & Visibility Revocation):**
   - `previewText` chỉ lưu đoạn trích bình luận ngắn ≤ 120 ký tự đã loại bỏ ký tự điều khiển / newline thừa; không lưu nội dung đầy đủ bài viết riêng tư.
   - Khi người dùng bấm vào thông báo dẫn tới bài viết/bình luận đã bị xóa, đổi sang `PRIVATE`, hoặc hai bên đã hủy kết bạn: quyền xem vẫn do `postService`/`commentService` kiểm tra trực tiếp tại thời điểm mở → trả `403`/`404`, frontend hiển thị thông báo *"Nội dung này không còn khả dụng hoặc bạn không có quyền xem"* mà không lộ dữ liệu.
5. **Chống XSS & Validation đầu vào:**
   - Backend validate chặt chẽ `@Valid`, độ dài `previewText`, `size` trong `[1, 50]`, cursor format; loại bỏ control characters trước khi lưu.
   - Frontend render `actor.displayName` và `previewText` thuần qua JSX escaping của React, tuyệt đối không dùng `dangerouslySetInnerHTML`.
6. **Bảo mật kênh truyền & Chống DoS SSE:**
   - Frontend tiếp tục dùng `@microsoft/fetch-event-source` gửi JWT qua HTTP Header `Authorization: Bearer ...` (**cấm tuyệt đối** truyền JWT qua query string `?token=...` để tránh lộ token trong access log Nginx/Gateway/trình duyệt).
   - Triển khai giới hạn số kết nối SSE đồng thời trên mỗi user tại Gateway (mặc định tối đa **5 kết nối/user**, khi vượt giới hạn trả `429 Too Many Requests` hoặc đóng kết nối cũ nhất theo cấu hình — xem *Open Questions*).
   - Mã hóa TLS 1.2/1.3 tại Nginx, `REQUIRE SSL` cho kết nối MariaDB staging/RDS, mạng nội bộ cách ly Kafka & Redis không mở public.

---

## 9. Tech Stack

| Tầng | Công nghệ & Phiên bản (xác minh từ repo) |
| :--- | :--- |
| **Backend (`notificationService`, `gateway`, producers)** | Java 21 (Temurin), Spring Boot `4.1.1`, Spring Cloud `2025.1.3`, JHipster Framework `9.3.0`, MapStruct `1.6.3`, SpringDoc OpenAPI `3.1.0` |
| **Eventing & Outbox** | Apache Kafka Native `4.3.1` (KRaft), Spring Cloud Stream Kafka, Namastack Outbox (`namastack-outbox-starter-jpa:1.1.0`, `namastack-outbox-kafka:1.1.0`) |
| **Database & Migration** | MariaDB `12.3.3` (Local) / AWS RDS MariaDB (Staging), Liquibase |
| **Cache & Realtime Fan-out** | Redis `8.10.1`, Spring Data Redis Reactive (`ReactiveStringRedisTemplate` tại Gateway), Redisson `4.7.0` / Spring Data Redis (tại `notificationService`) |
| **IAM & Service Discovery** | Keycloak `26.7.2` (Realm `jhipster`), HashiCorp Consul `2.0.3` |
| **Frontend** | React `19.0.0`, TypeScript `5.7.0`, Vite `8.0.5`, Tailwind CSS `4.0.0`, React Router `8.3.1`, Axios `1.20.0`, `@microsoft/fetch-event-source` `2.0.1`, `keycloak-js` `26.2.4` |
| **Testing** | JUnit 5, Mockito, AssertJ, Spring Boot Test, Spring Cloud Stream Test Binder, Testcontainers (MariaDB, Kafka, Redis), Node/Browser E2E tests |

---

## 10. Commands (Lệnh Thực thi Chuẩn)

```powershell
# Khởi động hạ tầng Docker local (MariaDB, Keycloak, Consul, Kafka, Redis, Zipkin)
. .\infrastructure\load-dev-env.ps1
.\infrastructure\start.ps1

# Chạy Notification Service (sau khi triển khai, Port 8087)
cd notificationService; .\mvnw.cmd spring-boot:run -Dspring-boot.run.profiles=dev

# Build & Unit Test từng Backend Service
cd notificationService; .\mvnw.cmd test
cd gateway; .\mvnw.cmd test
cd userService; .\mvnw.cmd test
cd postService; .\mvnw.cmd test
cd commentService; .\mvnw.cmd test

# Integration Test (bao gồm Testcontainers MariaDB / Kafka / Redis)
cd notificationService; .\mvnw.cmd verify -Pdev
cd gateway; .\mvnw.cmd verify -Pdev

# Kiểm tra code style / format (Spotless / Checkstyle nếu bật trong service)
cd notificationService; .\mvnw.cmd checkstyle:check

# Frontend: Dev, Type-check, Build, Format
cd frontend; npm run dev
cd frontend; npx tsc --noEmit
cd frontend; npm run build
cd frontend; npm run format
```

---

## 11. Project Structure (Cấu trúc Mã nguồn Dự kiến)

```text
fakebook/
├── spec/
│   └── SPEC-notifications.md                 # Tài liệu đặc tả này (Source of Truth)
├── notificationService/                      # [MỚI] Microservice quản lý Notification (Port 8087)
│   ├── pom.xml
│   └── src/
│       ├── main/java/com/minh/fakebook/notification/
│       │   ├── NotificationServiceApp.java
│       │   ├── administration/               # AccountAccessFilter, AccountDirectory, AccountState
│       │   ├── broker/                       # Kafka Consumers (FriendRequest, PostReaction, Comment, CommentReaction)
│       │   ├── client/                       # UserServiceClient (Feign + Internal OAuth2 + Fallback)
│       │   ├── config/                       # SecurityConfiguration, OutboxKafkaRoutingConfiguration, CacheConfiguration
│       │   ├── domain/                       # Notification entity + enums (NotificationType, NotificationEntityType)
│       │   ├── repository/                   # NotificationRepository (keyset pagination, unread count, mark read)
│       │   ├── security/                     # SecurityUtils, AuthoritiesConstants, AudienceValidator
│       │   ├── service/                      # NotificationService, NotificationIngestionService, ActorProfileResolver, NotificationRealtimePublisher
│       │   │   ├── dto/                      # NotificationDTO, NotificationPageDTO, ActorSummaryDTO, NotificationActionResponseDTO
│       │   │   ├── event/                    # EventEnvelope, incoming/outgoing event records
│       │   │   └── mapper/                   # NotificationMapper (MapStruct)
│       │   └── web/rest/                     # NotificationResource, errors/
│       ├── main/resources/config/
│       │   ├── application.yml               # Port 8087, Consul, Namastack Outbox, Redis
│       │   ├── application-dev.yml
│       │   ├── application-kafka.yml         # 4 consumer bindings + DLQs
│       │   └── liquibase/changelog/          # notifications table + indexes + outbox tables
│       └── test/java/com/minh/fakebook/notification/
│           ├── service/                      # Unit tests (business rules, dedup, self-action)
│           ├── broker/                       # Consumer idempotency & DLQ tests
│           └── web/rest/                     # NotificationResourceIT (Testcontainers)
├── gateway/                                  # [CẬP NHẬT] Redis Pub/Sub RealtimeEventHub + NotificationRealtimeConsumer
│   └── src/main/java/com/minh/fakebook/gateway/
│       ├── broker/                           # + NotificationRealtimeConsumerConfiguration, cập nhật FriendRequestEventConsumerConfiguration
│       ├── realtime/                         # Nâng cấp RealtimeEventHub -> Redis Pub/Sub, mở rộng RealtimeEvent
│       └── web/rest/RealtimeResource.java    # Siết chặt recipientId != null cho NOTIFICATION_*
├── userService/                              # [CẬP NHẬT] Phát FRIEND_REQUEST_ACCEPTED + POST /api/internal/user-profiles/batch
├── postService/                              # [CẬP NHẬT] Bổ sung trường additive cho PostReactionChangedEvent
├── commentService/                           # [CẬP NHẬT] Bổ sung trường additive cho CommentChangedEvent + phát CommentReactionChangedEvent + OutboxKafkaRoutingConfiguration
├── frontend/src/                             # [CẬP NHẬT]
│   ├── services/notificationService.ts       # API client (Axios `api`)
│   ├── services/realtimeService.ts           # Mở rộng union type RealtimeEvent
│   ├── providers/NotificationProvider.tsx    # State, SSE listener, reconnect reconciliation
│   ├── stores/notificationStore.ts           # Context hook
│   ├── components/navbar/NavBar.tsx          # Bật badge unreadCount realtime
│   └── components/navbar/NotificationsDropdown.tsx # UI đầy đủ (ALL/UNREAD, mark read/unread, mark all read, pagination)
└── infrastructure/                           # [CẬP NHẬT] DB init scripts, rds-bootstrap.sql, K8s manifest notificationservice.yaml & gateway HPA
```

---

## 12. Code Style (Quy chuẩn & Ví dụ Thực tế)

### 12.1. Backend (Java 21 / Spring Boot / Namastack Outbox / RFC 7807)
- Tuân thủ tách lớp `web.rest` → `service` → `repository` → `domain` (xem `docs/03-development/coding-guidelines.md`).
- Không trả JPA Entity ra Controller; dùng Java `record` cho Event/Response DTO bất biến hoặc MapStruct DTO.
- Không `@ManyToOne` chéo service; UUID lưu bằng `@JdbcTypeCode(SqlTypes.VARCHAR)` với `length = 36`.
- Ghi DB và `outbox.schedule(...)` trong cùng một `@Transactional`.

```java
// Ví dụ chuẩn phong cách Fakebook tại NotificationIngestionService
@Transactional
public void handlePostReaction(EventEnvelope<PostReactionChangedPayload> envelope) {
    var data = envelope.data();
    if (!"SET".equals(data.action()) || data.actorUserId().equals(data.postAuthorId())) {
        return; // Bỏ qua REMOVE và self-reaction
    }

    String dedupKey = "POST_REACTED:" + data.postId() + ":" + data.actorUserId();
    Optional<Notification> existing = notificationRepository.findByRecipientIdAndDedupKey(
        data.postAuthorId(), dedupKey
    );

    Notification saved;
    if (existing.isPresent()) {
        Notification current = existing.orElseThrow();
        current.setReactionType(data.reactionType());
        current.setSourceEventId(envelope.eventId());
        current.setUpdatedAt(Instant.now());
        saved = notificationRepository.saveAndFlush(current);
    } else {
        Notification created = Notification.builder()
            .id(UUID.randomUUID())
            .recipientId(data.postAuthorId())
            .actorId(data.actorUserId())
            .type(NotificationType.POST_REACTED)
            .entityType(NotificationEntityType.POST)
            .entityId(data.postId())
            .postId(data.postId())
            .reactionType(data.reactionType())
            .sourceEventId(envelope.eventId())
            .dedupKey(dedupKey)
            .read(false)
            .createdAt(data.occurredAt() != null ? data.occurredAt() : Instant.now())
            .updatedAt(Instant.now())
            .build();
        saved = notificationRepository.saveAndFlush(created);
    }

    long unreadCount = notificationRepository.countByRecipientIdAndReadFalse(saved.getRecipientId());
    outbox.schedule(
        NotificationRealtimeEvent.created(saved, unreadCount),
        "notification-recipient-" + saved.getRecipientId(),
        Map.of("destination", "notification-realtime-events")
    );
}
```

### 12.2. Frontend (React 19 / Strict TypeScript / Tailwind CSS v4)
- Dùng `api` từ `@/services/apis` (tự đính kèm & refresh JWT Keycloak, xử lý `ACCOUNT_SUSPENDED`).
- Không dùng `any`; định nghĩa đầy đủ interface trong `src/types/notification.ts` (hoặc `src/types/index.ts`).

```ts
export type NotificationType =
  | "FRIEND_REQUEST_RECEIVED"
  | "FRIEND_REQUEST_ACCEPTED"
  | "POST_REACTED"
  | "POST_COMMENTED"
  | "COMMENT_REPLIED"
  | "COMMENT_REACTED";

export interface NotificationItem {
  id: string;
  type: NotificationType;
  actor: {
    id: string;
    username: string;
    displayName: string;
    avatarMediaId: string | null;
  };
  target: {
    entityType: "FRIEND_REQUEST" | "FRIENDSHIP" | "POST" | "COMMENT";
    entityId: string;
    postId: string | null;
    commentId: string | null;
    friendRequestId: string | null;
  };
  reactionType: "LIKE" | "LOVE" | "HAHA" | "WOW" | "SAD" | "ANGRY" | null;
  previewText: string | null;
  read: boolean;
  readAt: string | null;
  createdAt: string;
  updatedAt: string;
}
```

---

## 13. Testing Strategy (Chiến lược Kiểm thử)

| Cấp độ | Công cụ & Vị trí | Phạm vi kiểm thử bắt buộc |
| :--- | :--- | :--- |
| **Unit Tests (Backend)** | JUnit 5, Mockito, AssertJ (`*/src/test/java`) | - Quy tắc sinh thông báo (6 loại sự kiện), lọc self-action, chống đúp `postAuthor == parentCommentAuthor`, upsert `dedup_key` khi đổi reaction, `read-all` với mốc `before`, idempotency `markRead`/`markUnread`, mã hóa/giải mã cursor.<br/>- Target coverage logic nghiệp vụ tại `notificationService`: **>= 85% line coverage**. |
| **Integration Tests (Backend + Testcontainers)** | `@SpringBootTest`, Testcontainers MariaDB + Kafka + Redis | - Full REST API test cho `NotificationResourceIT`: phân trang cursor, lọc `ALL`/`UNREAD`, IDOR (`404` khi truy cập notification người khác), `ROLE_INTERNAL` bị chặn (`403`), `AccountAccessFilter` chặn tài khoản bị suspend (`403`).<br/>- Kafka Consumer IT: kiểm chứng idempotency khi phát lặp cùng `eventId`, retry + DLQ khi payload lỗi.<br/>- Gateway Cross-Pod SSE IT: 2 instance Gateway kết nối cùng Redis + Kafka, xác minh client ở Pod 1 nhận event từ consumer ở Pod 2 và **không** nhận event của user khác. |
| **Contract / Compatibility Tests** | Spring Cloud Stream Test Binder / JSON serialization tests | - Xác minh `GatewayEventEnvelope` và các consumer hiện có (`ReactionEventConsumerConfiguration`, `CommentEventConsumerConfiguration`, `FriendRequestEventConsumerConfiguration`) vẫn parse tốt sau khi bổ sung trường additive. |
| **Frontend Tests & Manual Gate** | TypeScript `tsc --noEmit`, browser tests (`frontend/tests/`) | - Render `NotificationsDropdown` (empty, loading, ALL/UNREAD, mark read, mark all read), cập nhật badge khi nhận SSE `notification-created` và `notification-state-changed`, tái đồng bộ khi SSE reconnect.<br/>- Manual E2E gate qua Gateway với 2 tài khoản bình thường + kiểm tra trace Zipkin xuyên suốt `Producer -> Kafka -> NotificationService -> Gateway`. |

---

## 14. Boundaries (Ranh giới Thực thi)

- **Always do (Luôn thực hiện):**
  - Trích xuất `recipientId` từ `jwt.getSubject()`; không bao giờ tin tưởng `userId` do client truyền lên.
  - Ghi DB và lập lịch Namastack Outbox trong cùng một `@Transactional`.
  - Mọi thay đổi schema Kafka trên topic đang tồn tại phải tương thích ngược (chỉ thêm trường optional).
  - Quản lý mọi thay đổi schema DB qua Liquibase changelog (không bật `ddl-auto: update`).
  - Chạy unit test & integration test liên quan trước khi hoàn tất mỗi task.
- **Ask first (Hỏi xác nhận trước khi làm):**
  - Tạo microservice mới `notificationService` kèm cấu hình CI/CD (`.github/workflows/`), K8s manifests và script bootstrap DB.
  - Thêm dependency mới vào `pom.xml` hoặc `package.json`.
  - Thay đổi cấu hình Nginx/Ingress hoặc mở khóa `replicas > 1` cho `gateway` trên staging.
  - Thay đổi hành vi hiện có của `FriendRequestToast` hoặc thêm route mới `/posts/:postId` trên frontend.
- **Never do (Tuyệt đối không làm):**
  - Không commit secrets, mật khẩu DB, Keycloak client secret, hoặc chứng chỉ TLS.
  - Không truyền JWT access token qua URL query parameter cho kết nối SSE.
  - Không tạo khóa ngoại JPA/SQL trỏ sang database của microservice khác.
  - Không phát sóng (broadcast với `recipientId == null`) bất kỳ sự kiện `NOTIFICATION_*` nào qua SSE.
  - Không xóa hoặc tắt các test hiện có bị fail mà không có sự phê duyệt.

---

## 15. Out of Scope (Deferred — Backlog V2)

Các hạng mục dưới đây **không thuộc V1** và được ghi nhận cho các phiên bản tiếp theo:
- **Gộp nhóm thông báo động (Aggregation):** Gom nhiều người tương tác cùng 1 bài viết thành *"A, B và 5 người khác đã thích bài viết của bạn"* — để V2 vì tăng đáng kể độ phức tạp schema/ranking.
- **Thông báo nhắc tên / gắn thẻ bài viết (`POST_TAGGED`) và Theo dõi (`USER_FOLLOWED`):** Nằm ngoài 4 nhóm sự kiện yêu cầu V1; có thể bổ sung dễ dàng vào cùng pipeline Kafka ở V2.
- **Tùy chỉnh cài đặt thông báo (Notification Preferences / Mute post / Do Not Disturb):** Chưa yêu cầu trong V1.
- **Kênh ngoài ứng dụng (Email, Web Push VAPID, Mobile Push FCM/APNs):** V1 chỉ tập trung In-App Notification + Realtime SSE.
- **Xóa / Lưu trữ thủ công từng thông báo (`DELETE /api/notifications/{id}`):** V1 tập trung đọc/chưa đọc và dọn dẹp tự động theo retention.
- **Hoàn thiện UI Comment Reaction trên Frontend:** Hiện `CommentProvider.toggleLike` đang là mock local state; nối UI comment reaction với `POST /api/comment-reactions/toggle` được tách riêng (backend vẫn sẵn sàng phát `COMMENT_REACTION_CHANGED`).

---

## 16. Open Questions (Câu hỏi mở cần Người dùng Phê duyệt)

Trước khi chuyển sang **Phase 2 (Plan)**, vui lòng xác nhận các quyết định sau:

1. **Kiến trúc triển khai dịch vụ:** Bạn đồng ý tạo microservice độc lập **`notificationService` (Port `8087`, DB `notification_service`)** theo `ADR-001`, hay muốn tạm nhúng module Notification vào `userService` để giảm số container/service cần vận hành trên staging VM?
2. **Hành vi khi đổi loại cảm xúc (`LIKE` → `LOVE`) trên cùng bài viết/bình luận:**
   - *(Đề xuất)* Upsert bản ghi cũ theo `dedup_key` (cập nhật `reactionType` & `updatedAt`, không tăng `unreadCount` nếu đã có bản ghi chưa đọc, giữ nguyên `isRead=true` nếu user đã đọc trước đó để chống spam).
   - Hay bạn muốn đưa thông báo đó quay lại trạng thái `unread` và đẩy lên đầu danh sách?
3. **Điều hướng khi click thông báo bài viết / bình luận:** Frontend hiện chưa có route `/posts/:postId` (đang dùng `PostDetailModal`). Bạn muốn:
   - *(Đề xuất)* Thêm route `/posts/:postId` (hỗ trợ query `?commentId=...` để cuộn & highlight bình luận, chia sẻ link được), hay
   - Chỉ mở `PostDetailModal` trực tiếp từ `MainLayout` mà không thêm route mới?
4. **Hợp nhất `FriendRequestToast` hiện có:** Khi đã có `notification-created` cho `FRIEND_REQUEST_RECEIVED`, bạn muốn giữ `FriendRequestToast` (nút Chấp nhận / Từ chối nhanh ở góc dưới trái) chạy song song, hay chuyển sang nguồn sự kiện duy nhất từ `notification-created`?
5. **Giới hạn kết nối SSE mỗi user trên Gateway:** Mức đề xuất **tối đa 5 kết nối đồng thời/user** (khi vượt mức thì từ chối `429` hoặc đóng kết nối cũ nhất) có phù hợp không?
6. **Phạm vi `COMMENT_REACTED` ở V1:** Bạn muốn V1 chỉ phát event + xử lý backend cho `COMMENT_REACTED` (vì UI `CommentProvider.toggleLike` đang là stub), hay muốn nối luôn API `POST /api/comment-reactions/toggle` trên frontend ngay trong V1?
