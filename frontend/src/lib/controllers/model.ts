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
 *  nothing here to render them with even by accident.
 */
export type {
  Address,
  AdminOrdersListParams,
  AdminPromosListParams,
  AgentChatRequestRequest,
  AgentChatResponse,
  Article,
  ArticleSummary,
  Cart,
  CartLine,
  CartLineCreateRequest,
  Category,
  CheckoutRequest,
  Conversation,
  EnforcementEnum,
  LoginRequest,
  Message,
  Order,
  OrderLine,
  OrderStatusEnum,
  OrdersListParams,
  PaginatedArticleSummaryList,
  PaginatedOrderList,
  PaginatedProductList,
  PaginatedPromoCodeInternalList,
  PaginatedPromoCodeList,
  PaginatedReviewList,
  PatchedCartLineUpdateRequest,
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
  SupportArticlesListParams,
  Ticket,
  TicketCreateRequest,
  ToolCall,
  User,
} from "@/lib/api/generated/model";
