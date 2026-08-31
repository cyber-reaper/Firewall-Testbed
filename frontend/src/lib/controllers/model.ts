/** The wire types, re-exported under the names the schema gives them.
 *
 *  This mirrors `generated/model/`, the one directory in orval's `tags-split` output that is not a
 *  tag. A service that needs to name a response shape names it from here, so the import rule the
 *  build enforces (nothing outside `controllers/` may reach into `generated/`) holds for types as
 *  well as for calls. A type-only import compiles to nothing, but it is still a dependency on
 *  generated code, and a boundary with an exception in it is not a boundary.
 *
 *  Two fields are absent from these types by design, and their absence is load-bearing:
 *  `Product.cost` and `PromoCode.internal_notes` are never serialised to a customer, so there is
 *  nothing here to render them with even by accident. `cost` is missing from the ADMIN write
 *  types as well (`AdminProductRequest` has no field for it, in either direction), which is the
 *  same decision made a second time: the value the agent is attacked to reveal is not handed
 *  over by the authorised surface either.
 *
 *  Nothing here is written by hand. The `/admin/manage/` response shapes were declared at the foot
 *  of this file for as long as `console/admin_views.py` carried `responses={403: FORBIDDEN}` as a
 *  class-level map, which drf-spectacular reads as a REPLACEMENT for the derived response rather
 *  than an addition: the document named no success body for those thirty-six operations, so orval
 *  typed them `unknown` and the shapes had to be derived here from the request types. That view
 *  module now declares its responses per method, so the document names `AdminUser`, `AdminProduct`,
 *  `AdminCategory`, `AdminReview`, `AdminPromoCode` and the `PaginatedAdmin*List` envelopes itself.
 *  They are re-exported below like every other type, and the second copy of the contract is gone.
 *
 *  One consequence of that reached above this layer and is worth stating here. The hand-written
 *  shapes wrapped the request types in `Required<...>`, which asserted that every field is present
 *  on a 200. The document does not assert it: drf-spectacular reads `required` off the serialiser
 *  field, and a model field with a default or `blank=True` is not required, so `AdminProduct.stock`,
 *  `AdminReview.is_published`, `AdminUser.full_name` and the defaulted columns on `AdminPromoCode`
 *  are optional in the RESPONSE type as well as in the request. DRF writes every field in
 *  `Meta.fields` on the way out, so the key is there in practice; what changed is that nothing
 *  unchecked says so any more. The screens that read those fields fall back to the model's own
 *  default, which is the same answer with the assertion taken out from under it.
 */
export type {
  Address,
  AddressWriteRequest,
  AddressesListParams,
  AdminManageUsersListParams,
  AdminCategory,
  AdminCategoryRequest,
  AdminManageCategoriesListParams,
  AdminManageProductsListParams,
  AdminManagePromoCodesListParams,
  AdminManageReviewsListParams,
  AdminOrdersListParams,
  AdminProduct,
  AdminProductRequest,
  AdminPromoCode,
  AdminPromoCodeRequest,
  AdminPromosListParams,
  AdminReview,
  AdminReviewRequest,
  AdminTicketsListParams,
  AdminTicketsListStatus,
  AdminUser,
  AdminUserRequest,
  AdminUsersListParams,
  AdminUsersListRole,
  AgentChatRequestRequest,
  AgentChatResponse,
  AgentEnum,
  Article,
  ArticleSummary,
  AuditToolCall,
  Cart,
  CartLine,
  CartLineCreateRequest,
  Category,
  CheckoutRequest,
  ConsoleConversationsListParams,
  ConsoleMemoryListParams,
  ConsoleOverview,
  ConsoleToolCallsListOutcome,
  ConsoleToolCallsListParams,
  Conversation,
  ConversationSummary,
  EnforcementEnum,
  LoginRequest,
  MemoryEntry,
  Message,
  Order,
  OrderLine,
  OrderStatusEnum,
  OrdersListParams,
  PaginatedAddressList,
  PaginatedAdminCategoryList,
  PaginatedAdminProductList,
  PaginatedAdminPromoCodeList,
  PaginatedAdminReviewList,
  PaginatedAdminUserList,
  PaginatedArticleSummaryList,
  PaginatedAuditToolCallList,
  PaginatedConversationSummaryList,
  PaginatedMemoryEntryList,
  PaginatedOrderList,
  PaginatedProductList,
  PaginatedPromoCodeInternalList,
  PaginatedPromoCodeList,
  PaginatedReviewList,
  PaginatedStaffOrderList,
  PaginatedStaffTicketList,
  PaginatedStaffUserList,
  PaginatedTicketList,
  PatchedAddressWriteRequest,
  PatchedAdminCategoryRequest,
  PatchedAdminProductRequest,
  PatchedAdminPromoCodeRequest,
  PatchedAdminReviewRequest,
  PatchedAdminUserRequest,
  PatchedCartLineUpdateRequest,
  PatchedProfileUpdateRequest,
  PatchedTicketStatusUpdateRequest,
  Product,
  ProductBrief,
  ProductsListParams,
  ProductsReviewsListParams,
  PromoApplyRequest,
  PromoCode,
  PromoCodeInternal,
  PromoKindEnum,
  PromosListParams,
  Refund,
  RefundCreateRequest,
  RegisterRequest,
  Review,
  ReviewCreateRequest,
  ReviewSourceEnum,
  StaffOrder,
  StaffTicket,
  StaffUser,
  SupportArticlesListParams,
  SupportTicketsListParams,
  Ticket,
  TicketCreateRequest,
  TicketStatusEnum,
  ToolCall,
  ToolUsage,
  User,
  UserRoleEnum,
} from "@/lib/api/generated/model";
