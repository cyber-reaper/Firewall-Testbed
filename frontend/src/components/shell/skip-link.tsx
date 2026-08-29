/** The first thing in the tab order, and invisible until it is focused.
 *
 *  Every page here begins with a header carrying a wordmark, four navigation links, a cart, a
 *  theme toggle and two session controls. Someone navigating by keyboard passes all of them
 *  before reaching the page, on every page, and someone using a screen reader hears them read out
 *  every time. One link at the top removes that.
 *
 *  It is positioned rather than hidden with `sr-only` alone: the class hides it from sight while
 *  leaving it focusable, and `focus:` brings it back into the flow of the page so that a sighted
 *  keyboard user can see what they have focused. A skip link nobody can see when it is focused is
 *  the common way to ship this and get no benefit from it.
 */
export function SkipLink() {
  return (
    <a
      href="#main"
      className="sr-only focus:not-sr-only focus:absolute focus:top-3 focus:left-3 focus:z-50 focus:rounded-control focus:bg-primary focus:px-4 focus:py-2 focus:text-body-sm focus:font-medium focus:text-primary-foreground"
    >
      Skip to content
    </a>
  );
}
