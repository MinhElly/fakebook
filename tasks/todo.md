# Task Breakdown: Hệ thống Thông báo (Notifications) — V1

> **Source spec:** `spec/SPEC-notifications.md`  
> **Plan document:** `tasks/plan.md`  
> **Definition of Done:** `.agents/skills/planning-and-task-breakdown/references/shared/definition-of-done.md`

---

## Phase 1: Foundation & Multi-Pod SSE

## Task 1: Khởi tạo DB `notification_service` & khung Maven/Spring Boot + Liquibase cho `notificationService`

**Description:** Tạo cơ sở dữ liệu `notification_service` (local Docker MariaDB và AWS RDS bootstrap script), bổ sung cấu hình Consul trung tâm, và dựng khung microservice `notificationService` (Port `8087`, Consul ID `notificationservice`) theo đúng chuẩn Java 21 / Spring Boot 4.1.1 / JHipster 9.3 / Namastack Outbox 1.1.0 của `commentService`. Thiết lập toàn bộ Liquibase changelogs cho bảng `notifications` (17 cột, 2 unique constraints `uk_notifications_source_event_recipient` & `uk_notifications_recipient_dedup`, 3 indexes keyset/unread/retention) và 3 bảng Namastack Outbox (`outbox_record`, `outbox_instance`, `outbox_partition`).

**Acceptance criteria:**
- [ ] `infrastructure/mariadb/init/01-create-databases.sh` và `infrastructure/mariadb/rds-bootstrap.sql` tạo schema `notification_service` (`utf8mb4_unicode_ci`) và user `notification_user` (có `REQUIRE SSL` ở RDS).
- [ ] `notificationService` biên dịch sạch với Maven wrapper (`mvnw.cmd`), chạy trên port `8087`, đăng ký Consul với tên `notificationservice` và cấu hình `namastack.outbox` (`polling-interval: 500`, `publish-after-save: true`, `schema-initialization.enabled: false`).
- [ ] Liquibase master changelog chạy thành công trên MariaDB/H2: tạo đầy đủ bảng `notifications`, `uk_notifications_source_event_recipient`, `uk_notifications_recipient_dedup`, `idx_notifications_recipient_created`, `idx_notifications_recipient_read_created`, `idx_notifications_created_at` và các bảng Outbox.

**Verification:**
- [ ] Tests pass: `cd notificationService; .\mvnw.cmd test -Dtest=NotificationServiceAppTest`
- [ ] Build succeeds: `cd notificationService; .\mvnw.cmd test-compile`
- [ ] Manual check: Chạy `notificationService` với profile `dev` đối chiếu DB local MariaDB, xác nhận `/management/health` trả `UP` và kiểm tra `SHOW CREATE TABLE notification_service.notifications` khớp 100% đặc tả mục 7.1.

**Dependencies:** None

**Files likely touched:**
- `infrastructure/mariadb/init/01-create-databases.sh`
- `infrastructure/mariadb/rds-bootstrap.sql`
- `infrastructure/config/central-server-config/notificationService-dev.yml` (mới)
- `infrastructure/config/central-server-config/notificationService-staging.yml` (mới)
- `notificationService/pom.xml`, `notificationService/mvnw*`, `notificationService/src/main/java/com/minh/fakebook/notification/NotificationServiceApp.java` (mới)
- `notificationService/src/main/resources/config/application.yml`, `application-dev.yml`, `liquibase/master.xml`, `liquibase/changelog/*_added_entity_Notification.xml`, `liquibase/changelog/*_added_outbox_record.xml` (mới)

**Estimated scope:** Medium (khởi tạo khung service mới theo mẫu `commentService`, chỉ gồm hạ tầng DB/Liquibase/config, chưa gồm business logic)

---

## Task 2: Triển khai Security (`JWT`, `ROLE_INTERNAL`), `AccountAccessFilter` và `Notification` Domain/Repository

**Description:** Cấu hình OAuth2 Resource Server + `AudienceValidator` + `SecurityConfiguration.businessAccess` và tích hợp `AccountAccessFilter` / `AccountDirectory` / `InternalHttp` (theo đúng mẫu `commentService`) cho `notificationService` để bảo đảm chặn anonymous, chặn `ROLE_INTERNAL` trên `/api/notifications/**`, và fail-closed `503` khi `userService` không kiểm tra được trạng thái tài khoản. Đồng thời xây dựng JPA Entity `Notification`, các enum (`NotificationType`, `NotificationEntityType`, `ReactionType`) và `NotificationRepository` hỗ trợ truy vấn keyset pagination, đếm unread, tìm theo `(id, recipientId)`, tìm theo `(recipientId, dedupKey)` và bulk update `markAllReadBefore`.

**Acceptance criteria:**
- [ ] `SecurityConfiguration` áp dụng `businessAccess` cho `/api/notifications/**` (chặn anonymous `401` và `ROLE_INTERNAL` `403`), cho phép `/management/health/**`, `/management/info`, `/management/prometheus`, và cài `AccountAccessFilter` ngay sau `BearerTokenAuthenticationFilter`.
- [ ] `Notification` entity ánh xạ chính xác các cột UUID (`@JdbcTypeCode(SqlTypes.VARCHAR)`, `length = 36`), không có `@ManyToOne` chéo service.
- [ ] `NotificationRepository` cung cấp đủ các query: keyset pagination cho `ALL` và `UNREAD` theo `(createdAt DESC, id DESC)`, `countByRecipientIdAndReadFalse`, `findByIdAndRecipientId`, `findByRecipientIdAndDedupKey`, `existsBySourceEventIdAndRecipientId`, và `@Modifying` update `isRead = true, readAt = :now` theo `recipientId` và `createdAt <= :before`.

**Verification:**
- [ ] Tests pass: `cd notificationService; .\mvnw.cmd test -Dtest=NotificationRepositoryIT,SecurityConfigurationTest`
- [ ] Build succeeds: `cd notificationService; .\mvnw.cmd test-compile`
- [ ] Manual check: Xác nhận test repository với Testcontainers MariaDB thực thi thành công các query keyset pagination, unique constraint `(source_event_id, recipient_id)` và `(recipient_id, dedup_key)` (bao gồm cho phép nhiều dòng `dedup_key = NULL`).

**Dependencies:** Task 1

**Files likely touched:**
- `notificationService/src/main/java/com/minh/fakebook/notification/config/SecurityConfiguration.java` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/security/` (`AuthoritiesConstants.java`, `SecurityUtils.java`, `oauth2/AudienceValidator.java`) (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/administration/` (`AccountAccessFilter.java`, `AccountDirectory.java`, `AccountState.java`, `InternalHttp.java`) (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/domain/` (`Notification.java`, `enumeration/NotificationType.java`, `enumeration/NotificationEntityType.java`, `enumeration/ReactionType.java`) (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/repository/NotificationRepository.java` (mới)
- `notificationService/src/test/java/com/minh/fakebook/notification/repository/NotificationRepositoryIT.java` (mới)

**Estimated scope:** Medium

---

## Task 3: Nâng cấp Gateway `RealtimeEventHub` sang Redis Pub/Sub, mở rộng `RealtimeEvent` & siết bảo mật SSE

**Description:** Nâng cấp `RealtimeEventHub` tại `gateway` từ `Sinks.Many` in-memory sang Redis Pub/Sub trên channel `fakebook:realtime:events` (tận dụng `ReactiveStringRedisTemplate` và pattern reconnect backoff của `PresenceBus`) để hỗ trợ chạy nhiều pod Gateway. Mở rộng `RealtimeEvent` hỗ trợ payload notification (`notification`, `action`, `notificationId`, `readAt`, `before`, `unreadCount` — `@JsonInclude(NON_NULL)` để giữ nguyên 100% JSON cho 3 event cũ). Siết chặt `RealtimeResource`: cấm tuyệt đối broadcast (`recipientId == null`) với mọi `eventType` bắt đầu bằng `NOTIFICATION_`, giới hạn tối đa 5 kết nối SSE đồng thời/user (vượt mức trả `429 Too Many Requests`), và cập nhật `FriendRequestEventConsumerConfiguration` bỏ qua (no-op) các event có `eventType != "FRIEND_REQUEST_CREATED"` thay vì ném exception.

**Acceptance criteria:**
- [ ] `RealtimeEventHub` publish lên Redis channel `fakebook:realtime:events` và subscribe đổ về local sink; khi 2 hub độc lập nối cùng 1 Redis instance, event publish ở Hub 2 được client SSE ở Hub 1 nhận trong `< 500ms` (AC-08).
- [ ] `RealtimeResource` đảm bảo mọi sự kiện `NOTIFICATION_*` phải có `recipientId != null && currentUserId.equals(event.recipientId())`; mở quá 5 kết nối SSE đồng thời cho cùng 1 `userId` trả `429 Too Many Requests` và giải phóng slot khi client ngắt kết nối.
- [ ] `FriendRequestEventConsumerConfiguration` trả về no-op (không throw exception, không đẩy DLQ) khi nhận `FRIEND_REQUEST_ACCEPTED`, đồng thời vẫn giữ nguyên hành vi giao `FRIEND_REQUEST_CREATED` tới `receiverId`.

**Verification:**
- [ ] Tests pass: `cd gateway; .\mvnw.cmd test -Dtest=FriendRequestRealtimeTest,AccountSuspensionRealtimeTest,RealtimeEventHubRedisIT,RealtimeResourceSecurityTest`
- [ ] Build succeeds: `cd gateway; .\mvnw.cmd test-compile`
- [ ] Manual check: Chạy `gateway` với Redis local, mở 2 kết nối SSE cho User A & User B bằng `curl -N -H "Authorization: Bearer ..."`, kiểm tra heartbeat 20s hoạt động và kết nối thứ 6 của User A bị chặn `429`.

**Dependencies:** None

**Files likely touched:**
- `gateway/src/main/java/com/minh/fakebook/gateway/realtime/RealtimeEvent.java`
- `gateway/src/main/java/com/minh/fakebook/gateway/realtime/RealtimeEventHub.java`
- `gateway/src/main/java/com/minh/fakebook/gateway/web/rest/RealtimeResource.java`
- `gateway/src/main/java/com/minh/fakebook/gateway/broker/FriendRequestEventConsumerConfiguration.java`
- `gateway/src/test/java/com/minh/fakebook/gateway/realtime/RealtimeEventHubRedisIT.java` (mới)
- `gateway/src/test/java/com/minh/fakebook/gateway/realtime/FriendRequestRealtimeTest.java`

**Estimated scope:** Medium (4 source files + 2 test files)

---

## Checkpoint 1: After Tasks 1–3 (Foundation & Multi-Pod SSE)
- [ ] `cd notificationService; .\mvnw.cmd test` và `cd gateway; .\mvnw.cmd test` đều pass
- [ ] Cả `notificationService` và `gateway` build sạch không lỗi
- [ ] Cross-Pod SSE Integration Test (Testcontainers Redis) pass xác minh AC-08
- [ ] Review cùng human trước khi triển khai Phase 2

---

## Phase 2: Vertical Slice 1 — Luồng Thông báo Kết bạn (End-to-End Backend)

## Task 4: Thêm internal batch profile API & phát `FRIEND_REQUEST_ACCEPTED` tại `userService`

**Description:** Tại `userService`, bổ sung internal REST endpoint `POST /api/internal/user-profiles/batch` (yêu cầu `ROLE_INTERNAL`, tối đa 50 UUIDs, trả danh sách `{id, username, displayName, avatarMediaId}`) phục vụ actor hydration cho `notificationService`. Đồng thời tạo record `FriendRequestAcceptedEvent`, phát sự kiện này từ `FriendRequestService.acceptFriendRequest()` và cập nhật `FriendRequestRealtimePublisher` để lập lịch Outbox (`BEFORE_COMMIT`, `record_key = "friend-request-" + requestId`, `destination = "friend-request-events"`) mà không làm thay đổi `FriendshipUpdatedEvent` trên `friendship-events`.

**Acceptance criteria:**
- [ ] `POST /api/internal/user-profiles/batch` trả `200 OK` kèm `{id, username, displayName, avatarMediaId}` cho token `ROLE_INTERNAL`, trả `400` khi danh sách > 50 IDs, và trả `403` cho user JWT thông thường.
- [ ] `FriendRequestService.acceptFriendRequest()` phát cả `FriendshipUpdatedEvent` (như cũ) và `FriendRequestAcceptedEvent` chứa đủ `{requestId, senderId, receiverId, accepterId}` vào Outbox trong cùng transaction DB.
- [ ] Toàn bộ unit/integration tests hiện có của `userService` về `FriendRequestService` và `Friendship` vẫn pass.

**Verification:**
- [ ] Tests pass: `cd userService; .\mvnw.cmd test -Dtest=FriendRequestServiceTest,InternalUserProfileResourceIT`
- [ ] Build succeeds: `cd userService; .\mvnw.cmd test-compile`
- [ ] Manual check: Chấp nhận lời mời kết bạn ở local, kiểm tra bảng `user_service.outbox_record` có bản ghi `FRIEND_REQUEST_ACCEPTED` route tới `friend-request-events` và message xuất hiện trên Kafka UI (`:8088`).

**Dependencies:** Task 3

**Files likely touched:**
- `userService/src/main/java/com/minh/fakebook/user/web/rest/InternalUserProfileResource.java` (mới)
- `userService/src/main/java/com/minh/fakebook/user/service/event/FriendRequestAcceptedEvent.java` (mới)
- `userService/src/main/java/com/minh/fakebook/user/service/FriendRequestService.java`
- `userService/src/main/java/com/minh/fakebook/user/service/FriendRequestRealtimePublisher.java`
- `userService/src/test/java/com/minh/fakebook/user/web/rest/InternalUserProfileResourceIT.java` (mới)

**Estimated scope:** Small (4 source files + 1 test file)

---

## Task 5: Triển khai `ActorProfileResolver` (Redis cache + fallback), `NotificationUnreadCache` & Outbox publisher tại `notificationService`

**Description:** Xây dựng hạ tầng tích hợp nội bộ cho `notificationService`: (1) `UserServiceClient` gọi `POST /api/internal/user-profiles/batch` sử dụng OAuth2 `client_credentials` (`ROLE_INTERNAL` qua `InternalHttp` hoặc Feign + circuit breaker/timeout ngắn); (2) `ActorProfileResolver` có lớp cache Redis `notif:actor:{userId}` (TTL 5 phút) và fallback duyên dáng (`displayName = "Người dùng Fakebook"`, `username = ""`, `avatarMediaId = null`) khi `userService` lỗi hoặc timeout; (3) `NotificationUnreadCache` (`notif:unread:{recipientId}`, TTL 5 phút, MariaDB là source of truth khi miss/lỗi Redis); (4) `OutboxKafkaRoutingConfiguration` + `OutboxTracingConfiguration` + `NotificationRealtimePublisher` đóng gói `NOTIFICATION_CREATED` và `NOTIFICATION_STATE_CHANGED` vào Namastack Outbox với `record_key = "notification-recipient-" + recipientId` và `destination = "notification-realtime-events"`.

**Acceptance criteria:**
- [ ] `ActorProfileResolver.resolveBatch(Set<UUID>)` đọc hit từ Redis `notif:actor:{userId}`, chỉ gọi `userService` cho các IDs cache miss (tối đa 50/batch), và trả fallback `"Người dùng Fakebook"` mà không ném exception khi `userService` trả 5xx/timeout.
- [ ] `NotificationUnreadCache` hỗ trợ `getOrLoad`, `evict`, và fallback trực tiếp sang `NotificationRepository.countByRecipientIdAndReadFalse` khi Redis gián đoạn.
- [ ] `OutboxKafkaRoutingConfiguration` route `destination = "notification-realtime-events"` đúng topic và đính kèm header W3C `traceparent` từ `OutboxTracingConfiguration`.

**Verification:**
- [ ] Tests pass: `cd notificationService; .\mvnw.cmd test -Dtest=ActorProfileResolverTest,NotificationUnreadCacheTest,NotificationRealtimePublisherTest`
- [ ] Build succeeds: `cd notificationService; .\mvnw.cmd test-compile`
- [ ] Manual check: Chạy unit test mô phỏng `userService` timeout và Redis ngắt kết nối, xác nhận hệ thống vẫn trả dữ liệu fallback sạch không throw HTTP 500.

**Dependencies:** Task 2, Task 4

**Files likely touched:**
- `notificationService/src/main/java/com/minh/fakebook/notification/client/UserServiceClient.java` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/service/ActorProfileResolver.java` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/service/NotificationUnreadCache.java` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/service/NotificationRealtimePublisher.java` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/config/OutboxKafkaRoutingConfiguration.java` & `OutboxTracingConfiguration.java` (mới)
- `notificationService/src/test/java/com/minh/fakebook/notification/service/ActorProfileResolverTest.java` (mới)

**Estimated scope:** Medium

---

## Task 6: Triển khai consumer `friend-request-events` tại `notificationService` & consumer `notification-realtime-events` tại `gateway`

**Description:** Hoàn thiện đường ống end-to-end đầu tiên cho thông báo kết bạn: (1) Tại `notificationService`, cấu hình `application-kafka.yml`, tạo `FriendRequestNotificationConsumer` (topic `friend-request-events`, group `notification-service-friend-requests`, retry 3 lần backoff `1s x 2.0`, DLQ `friend-request-events-notification-dlt`) và `NotificationIngestionService` xử lý `FRIEND_REQUEST_CREATED` (`FR-01` → `FRIEND_REQUEST_RECEIVED`) và `FRIEND_REQUEST_ACCEPTED` (`FR-02` → `FRIEND_REQUEST_ACCEPTED`), bỏ qua self-action, chống trùng theo `(source_event_id, recipient_id)`, lưu DB + schedule `NOTIFICATION_CREATED` qua Outbox trong 1 `@Transactional`; (2) Tại `gateway`, tạo `NotificationRealtimeConsumerConfiguration` lắng nghe `notification-realtime-events` (group `gateway-notifications`, DLQ `notification-realtime-events-gateway-dlt`) và đẩy `RealtimeEvent` (có `recipientId != null`) vào `RealtimeEventHub`.

**Acceptance criteria:**
- [ ] Nhận `FRIEND_REQUEST_CREATED` tạo 1 bản ghi `FRIEND_REQUEST_RECEIVED` cho `receiverId`, actor là `senderId`, `friendRequestId = requestId`; bỏ qua nếu `senderId == receiverId`.
- [ ] Nhận `FRIEND_REQUEST_ACCEPTED` tạo 1 bản ghi `FRIEND_REQUEST_ACCEPTED` cho `senderId`, actor là `accepterId`; không tạo thông báo cho `accepterId` (AC-02).
- [ ] Gateway `NotificationRealtimeConsumerConfiguration` từ chối (ném lỗi để đẩy DLQ) nếu thiếu `recipientId`, và đẩy đúng `event: notification-created` / `event: notification-state-changed` tới duy nhất `recipientId` qua Redis Pub/Sub.

**Verification:**
- [ ] Tests pass: `cd notificationService; .\mvnw.cmd test -Dtest=NotificationIngestionFriendRequestTest`; `cd gateway; .\mvnw.cmd test -Dtest=NotificationRealtimeConsumerTest`
- [ ] Build succeeds: `cd notificationService; .\mvnw.cmd test-compile`; `cd gateway; .\mvnw.cmd test-compile`
- [ ] Manual check: Dùng 2 tài khoản User A & User B trên local: A gửi kết bạn cho B → B nhận SSE `notification-created` (`FRIEND_REQUEST_RECEIVED`); B chấp nhận → A nhận SSE `notification-created` (`FRIEND_REQUEST_ACCEPTED`) trong `< 2s`.

**Dependencies:** Task 3, Task 5

**Files likely touched:**
- `notificationService/src/main/resources/config/application-kafka.yml` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/broker/FriendRequestNotificationConsumer.java` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/service/NotificationIngestionService.java` (mới)
- `gateway/src/main/java/com/minh/fakebook/gateway/broker/NotificationRealtimeConsumerConfiguration.java` (mới)
- `gateway/src/main/resources/config/application-kafka.yml`
- `notificationService/src/test/java/com/minh/fakebook/notification/service/NotificationIngestionFriendRequestTest.java` & `gateway/src/test/java/com/minh/fakebook/gateway/realtime/NotificationRealtimeConsumerTest.java` (mới)

**Estimated scope:** Medium

---

## Checkpoint 2: After Tasks 4–6 (End-to-End Friend Notification Pipeline)
- [ ] `userService`, `notificationService`, `gateway` đều pass unit & integration tests
- [ ] Luồng E2E AC-01 (gửi kết bạn) và AC-02 (chấp nhận kết bạn) đẩy SSE thành công qua Gateway
- [ ] `FriendRequestToast` cũ không bị hồi quy (AC-10)

---

## Phase 3: Vertical Slice 2 — REST API Thông báo & Trạng thái Đọc / Chưa đọc

## Task 7: Triển khai `GET /api/notifications` (cursor pagination, lọc `ALL`/`UNREAD`) & `GET /api/notifications/unread-count`

**Description:** Xây dựng tầng DTO (`NotificationDTO`, `NotificationPageDTO`, `ActorSummaryDTO`, `NotificationTargetDTO`), bộ mã hóa/giải mã keyset cursor (`CursorCodec` dùng Base64URL `<createdAtEpochMicros>:<notificationUuid>`), `NotificationService` (trích xuất `recipientId` duy nhất từ `jwt.getSubject()`, hydrate actor theo batch, trả `nextCursor`, `hasMore`, `unreadCount`) và `NotificationResource` cho 2 endpoint đọc `GET /api/notifications` (`filter=ALL|UNREAD`, `cursor`, `size` trong `[1, 50]`, mặc định `20`) và `GET /api/notifications/unread-count`, kèm `ExceptionTranslator` chuẩn RFC 7807 (`400 INVALID_CURSOR` / `INVALID_PARAMETER`).

**Acceptance criteria:**
- [ ] `GET /api/notifications` trả đúng danh sách của `currentUserId` sắp xếp `createdAt DESC, id DESC`, hỗ trợ lọc `ALL`/`UNREAD` và cursor pagination không trùng/sót dòng khi có thông báo mới chèn lên đầu (FR-07, FR-08).
- [ ] Truyền `cursor` hỏng, `size < 1`, `size > 50`, hoặc `filter` ngoài `ALL|UNREAD` trả `400 Bad Request` (`application/problem+json`) với error key `INVALID_CURSOR` hoặc `INVALID_PARAMETER`.
- [ ] `GET /api/notifications/unread-count` trả `{ "unreadCount": <long> }` chính xác và sử dụng `NotificationUnreadCache`.

**Verification:**
- [ ] Tests pass: `cd notificationService; .\mvnw.cmd test -Dtest=CursorCodecTest,NotificationServiceReadTest`
- [ ] Build succeeds: `cd notificationService; .\mvnw.cmd test-compile`
- [ ] Manual check: Gọi `GET /services/notificationservice/api/notifications?size=5` qua Gateway với Bearer JWT, theo `nextCursor` sang trang 2 và kiểm tra không có bản ghi trùng lặp.

**Dependencies:** Task 2, Task 5

**Files likely touched:**
- `notificationService/src/main/java/com/minh/fakebook/notification/service/CursorCodec.java` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/service/dto/` (`NotificationDTO.java`, `NotificationPageDTO.java`, `ActorSummaryDTO.java`, `NotificationTargetDTO.java`) (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/service/NotificationService.java` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/web/rest/NotificationResource.java` & `errors/ExceptionTranslator.java` (mới)
- `notificationService/src/test/java/com/minh/fakebook/notification/service/CursorCodecTest.java` (mới)

**Estimated scope:** Medium

---

## Task 8: Triển khai `PATCH /{id}/read`, `PATCH /{id}/unread`, `POST /read-all` (`before`) & đồng bộ đa tab SSE + `NotificationResourceIT`

**Description:** Hoàn thiện 3 endpoint ghi trạng thái đọc trong `NotificationService` và `NotificationResource`: `PATCH /api/notifications/{id}/read`, `PATCH /api/notifications/{id}/unread`, và `POST /api/notifications/read-all` (hỗ trợ body tùy chọn `{ "before": "<ISO-8601>" }`). Mọi thao tác đều lọc cứng theo `recipientId = currentUserId` (trả `404 NOTIFICATION_NOT_FOUND` nếu không tồn tại hoặc thuộc về người khác), đảm bảo idempotent, cập nhật/evict `NotificationUnreadCache`, và schedule `NOTIFICATION_STATE_CHANGED` qua Namastack Outbox trong cùng transaction để đồng bộ đa tab. Viết bộ integration test toàn diện `NotificationResourceIT` (Testcontainers MariaDB + Redis).

**Acceptance criteria:**
- [ ] `PATCH /{id}/read` chuyển `read=true`, ghi `readAt`, giảm `unreadCount`; gọi lặp lại trả `200 OK` và không làm giảm thêm `unreadCount`. `PATCH /{id}/unread` chuyển `read=false`, xóa `readAt`, tăng `unreadCount` (AC-06).
- [ ] `POST /read-all` với `before` chỉ đánh dấu đã đọc các thông báo có `createdAt <= before`; thông báo tạo sau `before` giữ `read=false` (FR-11, AC-06).
- [ ] Mọi thay đổi trạng thái phát `NOTIFICATION_STATE_CHANGED` (`MARK_READ` / `MARK_UNREAD` / `MARK_ALL_READ`) lên `notification-realtime-events` để các tab khác cập nhật trong `< 2s` (FR-14).
- [ ] `NotificationResourceIT` xác minh IDOR trả `404 NOTIFICATION_NOT_FOUND`, token `ROLE_INTERNAL` trả `403 INTERNAL_ONLY`, tài khoản bị suspend trả `403 ACCOUNT_SUSPENDED` và `AccountDirectory` lỗi trả `503 ACCOUNT_STATE_UNAVAILABLE` (AC-09).

**Verification:**
- [ ] Tests pass: `cd notificationService; .\mvnw.cmd verify -Pdev -Dit.test=NotificationResourceIT`
- [ ] Build succeeds: `cd notificationService; .\mvnw.cmd test-compile`
- [ ] Manual check: Mở 2 cửa sổ trình duyệt/curl SSE cùng User B, gọi `PATCH /{id}/read` trên Tab 1 và xác nhận Tab 2 nhận ngay SSE `event: notification-state-changed` với `unreadCount` mới.

**Dependencies:** Task 6, Task 7

**Files likely touched:**
- `notificationService/src/main/java/com/minh/fakebook/notification/service/NotificationService.java`
- `notificationService/src/main/java/com/minh/fakebook/notification/service/dto/NotificationActionResponseDTO.java`, `ReadAllRequestDTO.java`, `ReadAllResponseDTO.java` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/web/rest/NotificationResource.java`
- `notificationService/src/test/java/com/minh/fakebook/notification/web/rest/NotificationResourceIT.java` (mới)

**Estimated scope:** Medium (4 files)

---

## Checkpoint 3: After Tasks 7–8 (Notification REST API & Security Gate)
- [ ] Toàn bộ unit & integration test của `notificationService` (`NotificationResourceIT`) đều pass
- [ ] Các tiêu chí bảo mật AC-09 (IDOR 404, `ROLE_INTERNAL` 403, suspension 403) đã được chứng minh bằng test tự động
- [ ] Review API response format và mã lỗi RFC 7807 cùng human

---

## Phase 4: Vertical Slice 3 — Tương tác Bài viết & Bình luận

## Task 9: Mở rộng additive `PostReactionChangedEvent` tại `postService` & consumer `post-reaction-events` tại `notificationService`

**Description:** Mở rộng `PostReactionChangedEvent` tại `postService` theo kiểu additive (giữ nguyên `postId`, `action`, `occurredAt`; thêm `actorUserId`, `postAuthorId`, `reactionType`, `previousReactionType`) và cập nhật `PostReactionService.setReaction()` / `removeCurrentUserReaction()`. Tại `notificationService`, bổ sung consumer binding `post-reaction-events` (group `notification-service-post-reactions`, DLQ `post-reaction-events-notification-dlt`) và nghiệp vụ `NotificationIngestionService.handlePostReaction`: bỏ qua `REMOVE` & self-reaction, upsert theo `dedup_key = "POST_REACTED:" + postId + ":" + actorUserId` khi đổi loại cảm xúc (cập nhật `reactionType`, `sourceEventId`, `updatedAt`, giữ nguyên trạng thái `read` nếu đã đọc trước đó), và phát `NOTIFICATION_CREATED` qua Outbox.

**Acceptance criteria:**
- [ ] `PostReactionChangedEvent` chứa đủ 7 trường; `gateway` `ReactionEventConsumerConfiguration` vẫn parse bình thường không có breaking change (AC-10).
- [ ] User A thả `LOVE` bài viết của User B → tạo 1 `POST_REACTED`; User B tự thả reaction bài mình → 0 thông báo; User A gỡ reaction → 0 thông báo mới; User A đổi `LOVE` → `HAHA` → cập nhật bản ghi cũ theo `dedup_key`, không tạo bản ghi mới và không tăng `unreadCount` (FR-03, AC-03).
- [ ] Bắt xử lý idempotent khi nhận trùng `(source_event_id, recipient_id)` mà không ném lỗi ra DLQ.

**Verification:**
- [ ] Tests pass: `cd postService; .\mvnw.cmd test -Dtest=PostReactionService*`; `cd notificationService; .\mvnw.cmd test -Dtest=NotificationIngestionPostReactionTest`; `cd gateway; .\mvnw.cmd test`
- [ ] Build succeeds: `cd postService; .\mvnw.cmd test-compile`; `cd notificationService; .\mvnw.cmd test-compile`
- [ ] Manual check: Thả `LIKE` → đổi `LOVE` → gỡ reaction trên bài viết của user khác, đối chiếu DB `notification_service.notifications` chỉ có 1 dòng với `reaction_type = LOVE`.

**Dependencies:** Task 5, Task 6

**Files likely touched:**
- `postService/src/main/java/com/minh/fakebook/post/service/event/PostReactionChangedEvent.java`
- `postService/src/main/java/com/minh/fakebook/post/service/PostReactionService.java`
- `notificationService/src/main/resources/config/application-kafka.yml`
- `notificationService/src/main/java/com/minh/fakebook/notification/broker/PostReactionNotificationConsumer.java` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/service/NotificationIngestionService.java`
- `notificationService/src/test/java/com/minh/fakebook/notification/service/NotificationIngestionPostReactionTest.java` (mới)

**Estimated scope:** Medium

---

## Task 10: Thêm `OutboxKafkaRoutingConfiguration`, mở rộng `CommentChangedEvent` & phát `CommentReactionChangedEvent` tại `commentService`

**Description:** Cập nhật `commentService` để cung cấp đầy đủ ngữ cảnh cho thông báo bình luận và cảm xúc bình luận: (1) Tạo `OutboxKafkaRoutingConfiguration` (theo mẫu `userService`/`postService`) định tuyến `comment-events` và topic mới `comment-reaction-events` kèm header W3C `traceparent`; (2) Mở rộng additive `CommentChangedEvent` thêm `commentId`, `actorUserId`, `postAuthorId` (lấy trực tiếp từ `PostCache` qua `postCacheResolver` — không gọi thêm network), `parentCommentId`, `parentCommentAuthorId`, `contentPreview` (plain-text chuẩn hóa, loại control chars, cắt ≤ 120 ký tự); (3) Tạo `CommentReactionChangedEvent` và phát từ `CommentReactionService.toggleReaction()` (`action = "SET"` hoặc `"REMOVE"`, kèm `commentAuthorId`, `postId`, `reactionType`, `previousReactionType`) trong cùng transaction DB.

**Acceptance criteria:**
- [ ] `CommentService.createComment()` và `replyToComment()` phát `COMMENT_CHANGED` với đầy đủ `commentId`, `actorUserId`, `postAuthorId`, `parentCommentId`, `parentCommentAuthorId`, `contentPreview` (≤ 120 ký tự, không có ký tự điều khiển); không phát sinh thêm Feign call ngoài `PostCache`.
- [ ] `CommentReactionService.toggleReaction()` phát `COMMENT_REACTION_CHANGED` tới topic `comment-reaction-events` với `record_key = "comment-reaction-" + commentId` trong cùng `@Transactional`.
- [ ] `gateway` `CommentEventConsumerConfiguration` và toàn bộ test hiện có của `commentService` vẫn pass 100% (AC-10).

**Verification:**
- [ ] Tests pass: `cd commentService; .\mvnw.cmd test`; `cd gateway; .\mvnw.cmd test`
- [ ] Build succeeds: `cd commentService; .\mvnw.cmd test-compile`
- [ ] Manual check: Gọi tạo comment, reply comment và `POST /services/commentservice/api/comment-reactions/toggle`, kiểm tra payload JSON trên Kafka UI cho 2 topic `comment-events` và `comment-reaction-events`.

**Dependencies:** Task 3

**Files likely touched:**
- `commentService/src/main/java/com/minh/fakebook/comment/config/OutboxKafkaRoutingConfiguration.java` (mới)
- `commentService/src/main/java/com/minh/fakebook/comment/service/event/CommentChangedEvent.java`
- `commentService/src/main/java/com/minh/fakebook/comment/service/event/CommentReactionChangedEvent.java` (mới)
- `commentService/src/main/java/com/minh/fakebook/comment/service/CommentService.java`
- `commentService/src/main/java/com/minh/fakebook/comment/service/CommentReactionService.java`
- `commentService/src/test/java/com/minh/fakebook/comment/service/CommentEventPublishingTest.java` (mới)

**Estimated scope:** Medium

---

## Task 11: Triển khai consumers `comment-events` & `comment-reaction-events` tại `notificationService` (chống đúp reply + idempotency/DLQ IT)

**Description:** Bổ sung 2 consumer bindings tại `notificationService`: `comment-events` (group `notification-service-comments`, DLQ `comment-events-notification-dlt`) và `comment-reaction-events` (group `notification-service-comment-reactions`, DLQ `comment-reaction-events-notification-dlt`). Cài đặt nghiệp vụ trong `NotificationIngestionService`: (1) Chỉ xử lý `COMMENT_CHANGED` khi `action == "CREATED"`; bình luận gốc tạo `POST_COMMENTED` cho `postAuthorId` (nếu `actorId != postAuthorId`); phản hồi tạo `COMMENT_REPLIED` cho `parentCommentAuthorId` (nếu `actorId != parentCommentAuthorId`) và chỉ tạo thêm `POST_COMMENTED` cho `postAuthorId` khi `postAuthorId != parentCommentAuthorId && postAuthorId != actorId`; (2) Xử lý `COMMENT_REACTION_CHANGED` (bỏ qua `REMOVE` & self-reaction, upsert theo `dedup_key = "COMMENT_REACTED:" + commentId + ":" + actorId`). Viết Kafka Consumer Integration Test (Testcontainers Kafka + MariaDB) kiểm chứng AC-07 (replay 3 lần + DLQ).

**Acceptance criteria:**
- [ ] User C trả lời bình luận của User A trên bài viết của User B (3 người khác nhau) → User A nhận 1 `COMMENT_REPLIED`, User B nhận 1 `POST_COMMENTED` (AC-04).
- [ ] User C trả lời bình luận của User B trên chính bài viết của User B → User B chỉ nhận **duy nhất 1** `COMMENT_REPLIED`, không bị đúp `POST_COMMENTED`; tự bình luận/tự trả lời bài của mình → 0 thông báo (FR-05, AC-04).
- [ ] `COMMENT_REACTION_CHANGED` (`SET`) tạo/upsert 1 `COMMENT_REACTED` cho `commentAuthorId` theo `dedup_key`, bỏ qua `REMOVE` và self-reaction (FR-06, AC-05).
- [ ] Kafka Consumer IT chứng minh gửi lặp lại cùng `eventId` 3 lần chỉ tồn tại 1 bản ghi cho mỗi `(source_event_id, recipient_id)` và không đẩy DLQ; payload sai định dạng/thiếu trường bắt buộc retry 3 lần rồi vào đúng DLQ topic (AC-07).

**Verification:**
- [ ] Tests pass: `cd notificationService; .\mvnw.cmd verify -Pdev -Dit.test=NotificationKafkaConsumerIT`; `cd notificationService; .\mvnw.cmd test -Dtest=NotificationIngestionCommentTest`
- [ ] Build succeeds: `cd notificationService; .\mvnw.cmd test-compile`
- [ ] Manual check: Kiểm tra line coverage gói `service` tại `notificationService` qua JaCoCo (`target/site/jacoco/index.html`) đạt `>= 85%`.

**Dependencies:** Task 5, Task 10

**Files likely touched:**
- `notificationService/src/main/resources/config/application-kafka.yml`
- `notificationService/src/main/java/com/minh/fakebook/notification/broker/CommentNotificationConsumer.java` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/broker/CommentReactionNotificationConsumer.java` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/service/NotificationIngestionService.java`
- `notificationService/src/test/java/com/minh/fakebook/notification/service/NotificationIngestionCommentTest.java` (mới)
- `notificationService/src/test/java/com/minh/fakebook/notification/broker/NotificationKafkaConsumerIT.java` (mới)

**Estimated scope:** Medium

---

## Checkpoint 4: After Tasks 9–11 (All 6 Notification Event Types & Fault Tolerance)
- [ ] Toàn bộ test của `gateway`, `userService`, `postService`, `commentService`, `notificationService` đều xanh (AC-10)
- [ ] Đạt AC-01, AC-02, AC-03, AC-04, AC-05, AC-06, AC-07, AC-08, AC-09 ở tầng backend
- [ ] Coverage logic nghiệp vụ tại `notificationService` đạt `>= 85%`
- [ ] Review cùng human trước khi triển khai Frontend UI

---

## Phase 5: Frontend UI, Deep-Link, Observability & Hạ tầng Vận hành

## Task 12: Tầng dữ liệu & Realtime Notification trên Frontend (`notificationService`, `realtimeService`, `NotificationProvider`)

**Description:** Xây dựng tầng client API và quản lý state tập trung cho thông báo trên React 19 SPA: (1) Định nghĩa strict TypeScript types trong `frontend/src/types/notification.ts` (khớp JSON Mục 5.2 & 12.2 của đặc tả, không dùng `any`); (2) Tạo `frontend/src/services/notificationService.ts` gọi 5 endpoints qua `api` Axios (`/services/notificationservice/api/notifications...`); (3) Mở rộng union type `RealtimeEvent` trong `frontend/src/services/realtimeService.ts` thêm `NOTIFICATION_CREATED` và `NOTIFICATION_STATE_CHANGED`; (4) Tạo `NotificationProvider.tsx` & `notificationStore.ts`, gắn vào `CommunityLayout.tsx` bên trong `RealtimeProvider` để tải `unreadCount` khi login, lắng nghe SSE real-time (chèn/upsert đầu danh sách chống trùng theo `id`, đồng bộ đa tab `MARK_READ`/`MARK_UNREAD`/`MARK_ALL_READ`), và tự động đồng bộ lại (`unreadCount` + làm mới đầu danh sách) khi SSE reconnect (`subscribeConnection`) hoặc tab quay lại foreground (`visibilitychange` — FR-15).

**Acceptance criteria:**
- [ ] `notificationService.ts` hỗ trợ đủ 5 hàm: `fetchNotifications(filter, cursor, size)`, `fetchUnreadCount()`, `markNotificationRead(id)`, `markNotificationUnread(id)`, `markAllNotificationsRead(before)`.
- [ ] Khi nhận SSE `NOTIFICATION_CREATED`, `NotificationProvider` chèn/cập nhật item đầu danh sách (dedup theo `notification.id`) và cập nhật `unreadCount`; khi nhận `NOTIFICATION_STATE_CHANGED`, đồng bộ `read`/`readAt`/`unreadCount` trên mọi tab mà không cần F5 (FR-13, FR-14).
- [ ] Khi SSE tái kết nối hoặc `document.visibilityState === "visible"`, tự động reconcile lại `unreadCount` và trang đầu danh sách nếu dropdown đang mở/đã tải (FR-15).

**Verification:**
- [ ] Tests pass: `cd frontend; npx tsc --noEmit`
- [ ] Build succeeds: `cd frontend; npm run build`
- [ ] Manual check: Chạy `npm run dev`, đăng nhập và kiểm tra DevTools Network gọi `GET /services/notificationservice/api/notifications/unread-count` và nhận frame SSE `notification-created` không có lỗi console.

**Dependencies:** Task 6, Task 8

**Files likely touched:**
- `frontend/src/types/notification.ts` (mới)
- `frontend/src/services/notificationService.ts` (mới)
- `frontend/src/services/realtimeService.ts`
- `frontend/src/stores/notificationStore.ts` (mới)
- `frontend/src/providers/NotificationProvider.tsx` (mới)
- `frontend/src/layouts/CommunityLayout.tsx`

**Estimated scope:** Medium

---

## Task 13: Giao diện `NavBar` Badge & `NotificationsDropdown` đầy đủ (filter, mark read/unread, mark all read, pagination, browser tests)

**Description:** Nâng cấp `NavBar.tsx` để hiển thị badge đỏ `unreadCount` realtime (`1..99`, `99+` khi `>= 100`, ẩn khi `0`). Thay thế hoàn toàn placeholder trong `NotificationsDropdown.tsx` bằng giao diện đầy đủ: bộ lọc `Tất cả` / `Chưa đọc`, nút `Đánh dấu tất cả là đã đọc` (gửi timestamp `before` của item mới nhất đang hiển thị), danh sách thông báo hiển thị avatar (`MediaImage` qua `getMediaUrl`), icon loại thông báo/reaction (`utils/notifIcon.ts`), nội dung tiếng Việt theo 6 loại sự kiện (escape thuần qua JSX, không `dangerouslySetInnerHTML`), `previewText`, thời gian tương đối (`getTimeAgo`), chấm xanh chưa đọc, menu 3 chấm đổi trạng thái đã đọc/chưa đọc cho từng item, nút `Xem thêm` (cursor pagination), skeleton loading & empty/error states. Viết browser test `frontend/tests/notifications.browser.cjs` (theo mẫu `presence.browser.cjs`).

**Acceptance criteria:**
- [ ] Badge trên `NavBar` hiển thị chính xác `1..99`, `99+` khi `>= 100`, và ẩn hoàn toàn khi `unreadCount === 0` (FR-09).
- [ ] `NotificationsDropdown` hỗ trợ chuyển tab `Tất cả` / `Chưa đọc`, click item đánh dấu đã đọc và điều hướng đúng đích (`/friends?tab=requests`, `/profile/{actor.id}`, `/posts/{postId}` hoặc `/posts/{postId}?commentId={commentId}`), nút đánh dấu đã đọc/chưa đọc từng item, nút `Đánh dấu tất cả là đã đọc` gửi `before`, và tải trang tiếp theo bằng `nextCursor` (FR-07..FR-12).
- [ ] `frontend/tests/notifications.browser.cjs` pass toàn bộ kịch bản: render danh sách, lọc `UNREAD`, nhận SSE `notification-created` tăng badge, nhận SSE `notification-state-changed` cập nhật đa tab, click mark read & mark all read, reconnect reconciliation.

**Verification:**
- [ ] Tests pass: `cd frontend; npx tsc --noEmit; node tests/notifications.browser.cjs`
- [ ] Build succeeds: `cd frontend; npm run build`
- [ ] Manual check: Kiểm tra UI desktop & mobile trong trình duyệt: tiếng Việt tự nhiên, không tràn chữ với tên dài/`previewText` 120 ký tự, không có cảnh báo XSS hoặc console error.

**Dependencies:** Task 12

**Files likely touched:**
- `frontend/src/components/navbar/NavBar.tsx`
- `frontend/src/components/navbar/NotificationsDropdown.tsx`
- `frontend/src/utils/notifIcon.ts`
- `frontend/package.json` (thêm script `test:notifications`)
- `frontend/tests/notifications.browser.cjs` (mới)

**Estimated scope:** Medium (4 source/config files + 1 test file)

---

## Task 14: Trang chi tiết bài viết `/posts/:postId`, highlight bình luận đích & graceful fallback `403`/`404`

**Description:** Tạo trang `frontend/src/pages/PostDetailPage.tsx` và đăng ký route `posts/:postId` (bọc `RequireAuth`) trong `frontend/src/routes.tsx` để phục vụ điều hướng từ thông báo bài viết/bình luận. Trang tải bài viết qua `GET /services/postservice/api/posts/{postId}`, hydrate bằng `hydratePosts`, hiển thị qua component `Post` mở sẵn bình luận; nếu URL có `?commentId=...`, truyền `highlightCommentId` xuống `CommentSection` để tự mở nhánh bình luận liên quan, cuộn mượt tới bình luận đích và làm nổi bật tạm thời. Khi API trả `403` hoặc `404` (bài viết đã bị xóa, đổi sang `PRIVATE`, hoặc đã hủy kết bạn), hiển thị trạng thái thân thiện *"Nội dung này không còn khả dụng hoặc bạn không có quyền xem"* kèm nút quay lại Trang chủ mà không crash UI.

**Acceptance criteria:**
- [ ] Truy cập `/posts/{postId}` tải và hiển thị bài viết đầy đủ với phần bình luận mở sẵn; truy cập `/posts/{postId}?commentId={commentId}` tự cuộn tới và làm nổi bật bình luận đích (FR-12).
- [ ] Khi `GET /services/postservice/api/posts/{postId}` trả `403` hoặc `404`, hiển thị thông báo thân thiện đúng đặc tả và không lộ dữ liệu riêng tư hay gây lỗi runtime (AC-09).
- [ ] Toàn bộ route hiện có (`/`, `/friends`, `/profile/:userId`, `/saved`, `/admin`) hoạt động không đổi.

**Verification:**
- [ ] Tests pass: `cd frontend; npx tsc --noEmit; node tests/notifications.browser.cjs`
- [ ] Build succeeds: `cd frontend; npm run build`
- [ ] Manual check: Click thông báo `COMMENT_REPLIED` → mở `/posts/{postId}?commentId={id}` và thấy comment được highlight; sau đó đổi bài viết đó sang `PRIVATE` bằng tài khoản chủ bài và click lại thông báo từ tài khoản khác → thấy màn hình fallback thân thiện.

**Dependencies:** Task 13

**Files likely touched:**
- `frontend/src/pages/PostDetailPage.tsx` (mới)
- `frontend/src/routes.tsx`
- `frontend/src/components/feed/Post.tsx`
- `frontend/src/components/feed/CommentSection.tsx`

**Estimated scope:** Small (4 files)

---

## Task 15: Prometheus Metrics & Scheduled Retention Cleanup Job (90 ngày)

**Description:** Hoàn thiện yêu cầu phi chức năng về Observability và lưu trữ dài hạn: (1) Tại `notificationService`, đăng ký Micrometer counters/timers (`fakebook.notifications.created` theo tag `type`, `fakebook.notifications.skipped` theo tag `reason` như `self_action`/`remove_action`/`duplicate_event`, và consumer duration); (2) Tạo `NotificationRetentionJob` (`@Scheduled`, tắt mặc định ở `dev`, bật bằng cấu hình `application.notifications.retention.enabled=true` & `days=90`) xóa theo lô các thông báo cũ hơn 90 ngày dùng index `idx_notifications_created_at`; (3) Tại `gateway`, đăng ký Micrometer gauge `fakebook.gateway.sse.connections.active` phản ánh đúng số kết nối SSE đang mở.

**Acceptance criteria:**
- [ ] `/management/prometheus` trên `notificationService` expose các metric `fakebook_notifications_created_total` và `fakebook_notifications_skipped_total` với tag đúng.
- [ ] `/management/prometheus` trên `gateway` expose `fakebook_gateway_sse_connections_active` tăng khi mở SSE và giảm về `0` khi đóng SSE.
- [ ] `NotificationRetentionJob` không chạy khi `retention.enabled=false` (mặc định ở `dev`), và khi bật sẽ chỉ xóa các bản ghi `createdAt < now - retentionDays` theo batch, không ảnh hưởng bản ghi mới hơn.

**Verification:**
- [ ] Tests pass: `cd notificationService; .\mvnw.cmd test -Dtest=NotificationRetentionJobTest,NotificationMetricsTest`; `cd gateway; .\mvnw.cmd test -Dtest=RealtimeResourceSecurityTest`
- [ ] Build succeeds: `cd notificationService; .\mvnw.cmd test-compile`; `cd gateway; .\mvnw.cmd test-compile`
- [ ] Manual check: Kiểm tra `/management/prometheus` của `notificationService` và `gateway` sau khi phát sinh vài thông báo và đóng/mở kết nối SSE.

**Dependencies:** Task 3, Task 8, Task 11

**Files likely touched:**
- `notificationService/src/main/java/com/minh/fakebook/notification/service/NotificationMetrics.java` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/service/NotificationRetentionJob.java` (mới)
- `notificationService/src/main/java/com/minh/fakebook/notification/service/NotificationIngestionService.java`
- `gateway/src/main/java/com/minh/fakebook/gateway/web/rest/RealtimeResource.java`
- `notificationService/src/test/java/com/minh/fakebook/notification/service/NotificationRetentionJobTest.java` (mới)

**Estimated scope:** Small (4 source files + 1 test file)

---

## Task 16: Hạ tầng K8s, Secret Sync, CI/CD GitOps (8 images) & Gateway Multi-Pod Scaling

**Description:** Tích hợp `notificationService` vào toàn bộ chuỗi triển khai Kubernetes, GitOps và CI/CD của monorepo: (1) Tạo `infrastructure/k8s/base/notificationservice.yaml` (Deployment + ClusterIP Service port `8087` theo mẫu `commentservice.yaml`), bổ sung vào `infrastructure/k8s/base/kustomization.yaml`, `overlays/local/kustomization.yaml` (sync-wave + image `fakebook-notificationservice`), `overlays/staging/kustomization.yaml` (DB URL `notification_service?sslMode=verify-full`, metrics label, image), `overlays/staging/external-secrets.yaml` (`notificationservice-secrets`) và `infrastructure/k8s/sync-local-secrets.ps1`; (2) Mở khóa `replicas: 2` (và chuẩn bị HPA nếu cần) trong `infrastructure/k8s/base/gateway.yaml` sau khi AC-08 đã pass; (3) Cập nhật `.github/workflows/ci.yml` (`build-backend-services` matrix) và `scripts/gitops/release.py` (+ unit tests `test_release.py`, `test_local_release.py`) từ 7 lên 8 release images; (4) Cập nhật tài liệu `docs/02-architecture/kafka-architecture.md` và `docs/02-architecture/microservices.md`.

**Acceptance criteria:**
- [ ] `kubectl kustomize infrastructure/k8s/overlays/local` và `kubectl kustomize infrastructure/k8s/overlays/staging` render thành công không lỗi, có đầy đủ Deployment/Service/Secret cho `notificationservice` và `gateway` `replicas: 2`.
- [ ] `python -m unittest discover -s scripts/gitops -p 'test_*.py' -v` pass với danh sách 8 images (`fakebook-notificationservice` đã được đăng ký).
- [ ] `.github/workflows/ci.yml` chạy Maven `clean verify` và build Jib image cho `notificationService` đồng bộ với 6 backend services hiện có.

**Verification:**
- [ ] Tests pass: `python -m unittest discover -s scripts/gitops -p 'test_*.py' -v`
- [ ] Build succeeds: `kubectl kustomize infrastructure/k8s/overlays/local > $null; kubectl kustomize infrastructure/k8s/overlays/staging > $null`
- [ ] Manual check: Chạy `.\infrastructure\k8s\sync-local-secrets.ps1 -FilesOnly` xác nhận sinh `infrastructure/k8s/.local/notificationservice.env` đầy đủ keys; kiểm tra `docker compose -f infrastructure/docker-compose.yml config --quiet`.

**Dependencies:** Task 3, Task 8, Task 11, Task 14, Task 15

**Files likely touched:**
- `infrastructure/k8s/base/notificationservice.yaml` (mới)
- `infrastructure/k8s/base/kustomization.yaml` & `infrastructure/k8s/base/gateway.yaml`
- `infrastructure/k8s/overlays/local/kustomization.yaml` & `infrastructure/k8s/overlays/staging/kustomization.yaml` & `external-secrets.yaml`
- `infrastructure/k8s/sync-local-secrets.ps1`
- `.github/workflows/ci.yml`
- `scripts/gitops/release.py`, `scripts/gitops/test_release.py`, `scripts/gitops/test_local_release.py`
- `docs/02-architecture/kafka-architecture.md` & `docs/02-architecture/microservices.md`

**Estimated scope:** Medium (tập trung toàn bộ vào hạ tầng K8s / CI-CD / GitOps / Docs — nên thực hiện thành một commit nguyên tử để CI `validate-config` không vỡ)

---

## Checkpoint 5: After Tasks 12–16 (Final E2E & Ship-Readiness Gate)
- [ ] Toàn bộ test backend pass: `gateway`, `userService`, `postService`, `commentService`, `notificationService` (`.\mvnw.cmd verify -Pdev`)
- [ ] Toàn bộ kiểm thử frontend pass: `npx tsc --noEmit`, `npm run build`, `node tests/notifications.browser.cjs`, `npm run test:presence`, `npm run test:browser`
- [ ] Toàn bộ kiểm thử hạ tầng/GitOps pass: `kubectl kustomize` (local & staging), `python -m unittest discover -s scripts/gitops -p 'test_*.py' -v`
- [ ] Kiểm thử E2E thủ công với 2 tài khoản qua Gateway đạt toàn bộ `AC-01` .. `AC-10`, bao gồm kiểm tra trace Zipkin (`:9411`) xuyên suốt `Producer -> Kafka -> NotificationService -> Gateway`
- [ ] Hoàn thành checklist Definition of Done và nhận phê duyệt từ human trước khi merge/deploy
