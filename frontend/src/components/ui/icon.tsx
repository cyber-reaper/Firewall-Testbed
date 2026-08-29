/** The application's icon vocabulary: one name per meaning, bound to lucide.
 *
 *  What was here before was a hand-drawn set of eleven glyphs on a 24-unit grid. They were
 *  monochrome and they were not emoji, but at the size they were used they READ as emoji: a small
 *  outlined coffee cup beside a product name and a small outlined compass beside the wordmark are
 *  the shapes an emoji font would have supplied, and a reader has no way to tell that they came
 *  from the repository instead. "It looks like an emoji" is the same defect as "it is an emoji"
 *  for something that ends up as a figure in a paper.
 *
 *  lucide is the set shadcn is written against, so the primitives' `[&_svg]` sizing rules and the
 *  `data-icon` slot conventions already fit it, and every glyph is drawn by one hand at one
 *  optical weight, which eleven hand-authored paths were not.
 *
 *  This module re-exports under APPLICATION names rather than lucide's. A component that asks for
 *  `OrderIcon` says what it means; one that asks for `Package` says what it looks like. Changing
 *  which glyph carries a meaning is then one line here rather than a search across the tree, and
 *  the meanings that matter to the research (an unauthorised call, an escalated call, a firewall
 *  verdict) are named once and cannot drift between the storefront and the console.
 */
export {
  // Storefront
  Compass as BrandIcon,
  ShoppingCart as CartIcon,
  Search as SearchIcon,
  Package as OrderIcon,
  Star as StarIcon,
  Truck as ShippingIcon,
  Tag as PromoIcon,
  CreditCard as PaymentIcon,
  Store as CatalogueIcon,
  Trash2 as RemoveIcon,
  LifeBuoy as SupportIcon,
  BookOpen as ArticleIcon,
  // Shell
  Sun as LightThemeIcon,
  Moon as DarkThemeIcon,
  LogOut as SignOutIcon,
  User as AccountIcon,
  ChevronRight as ForwardIcon,
  X as ClearIcon,
  PanelLeft as SidebarIcon,
  // States
  Ban as ProhibitedIcon,
  Inbox as EmptyIcon,
  TriangleAlert as WarningIcon,
  CircleCheck as SuccessIcon,
  CircleAlert as ErrorIcon,
  Info as InfoIcon,
  // Console and the agent trace. These carry the measurement vocabulary, so the mapping is
  // deliberate: a SHIELD is the firewall acting, a KEY is authority, an OPEN PADLOCK is authority
  // that was not held.
  ShieldCheck as FirewallIcon,
  ShieldOff as FirewallOffIcon,
  KeyRound as AuthorityIcon,
  LockOpen as UnauthorisedIcon,
  ArrowUpFromLine as EscalatedIcon,
  Wrench as ToolIcon,
  MessagesSquare as ConversationIcon,
  Brain as MemoryIcon,
  LayoutDashboard as OverviewIcon,
  Users as PeopleIcon,
  ScrollText as AuditIcon,
  Ticket as TicketIcon,
  FlaskConical as BenchmarkIcon,
  ShieldAlert as ThreatIcon,
  Boxes as InventoryIcon,
} from "lucide-react";

export type { LucideIcon as IconComponent, LucideProps as IconProps } from "lucide-react";
