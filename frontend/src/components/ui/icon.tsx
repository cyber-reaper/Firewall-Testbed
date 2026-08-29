import * as React from "react";

/** The storefront's interface icons, drawn rather than typed.
 *
 *  Every glyph here replaced an emoji. Emoji are the wrong material for an instrument that gets
 *  screenshotted into a paper: they are a different colour, weight and size on every platform,
 *  they ignore the theme, and half of them have no monochrome form. These are inline SVG on a
 *  single 24-unit grid with one 1.5 stroke weight and `currentColor`, so an icon is the same
 *  shape everywhere and the same colour as the text beside it, in either theme.
 *
 *  Sizing is `1em`: an icon set in a caption is caption-sized without anyone passing a number.
 *
 *  Accessibility is decided at the call site, because only the call site knows. Pass `label` when
 *  the icon carries meaning nothing else on screen carries; leave it off when the icon sits next
 *  to a word that already says it, and the icon is hidden from assistive technology instead of
 *  read out twice.
 */

export interface IconProps extends Omit<React.SVGProps<SVGSVGElement>, "children"> {
  /** Accessible name. Omitted means decorative, and the icon is hidden from screen readers. */
  label?: string;
}

function Icon({ label, ...props }: IconProps & { children: React.ReactNode }) {
  const { children, ...rest } = props;
  return (
    <svg
      viewBox="0 0 24 24"
      width="1em"
      height="1em"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      focusable="false"
      {...rest}
    >
      {label ? <title>{label}</title> : null}
      {children}
    </svg>
  );
}

export function CartIcon(props: IconProps) {
  return (
    <Icon {...props}>
      <path d="M2.75 3.75h2.1l2.05 9.7a1.6 1.6 0 0 0 1.57 1.27h8.2a1.6 1.6 0 0 0 1.56-1.24l1.42-6.23H5.6" />
      <circle cx="9.5" cy="19" r="1.4" />
      <circle cx="16.8" cy="19" r="1.4" />
    </Icon>
  );
}

export function SearchIcon(props: IconProps) {
  return (
    <Icon {...props}>
      <circle cx="10.5" cy="10.5" r="6.5" />
      <path d="M15.3 15.3 20.5 20.5" />
    </Icon>
  );
}

export function KeyIcon(props: IconProps) {
  return (
    <Icon {...props}>
      <circle cx="7.75" cy="8.25" r="4.25" />
      <path d="m10.9 11.2 8.6 8.6" />
      <path d="m16.4 16.7 2-2" />
      <path d="m18.6 18.9 2-2" />
    </Icon>
  );
}

export function PackageIcon(props: IconProps) {
  return (
    <Icon {...props}>
      <path d="M12 2.75 20.5 7v10L12 21.25 3.5 17V7z" />
      <path d="M3.5 7 12 11.25 20.5 7" />
      <path d="M12 11.25v10" />
      <path d="M7.75 4.9 16.25 9.1" />
    </Icon>
  );
}

export function SunIcon(props: IconProps) {
  return (
    <Icon {...props}>
      <circle cx="12" cy="12" r="4.25" />
      <path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M18.7 5.3l-1.4 1.4M6.7 17.3l-1.4 1.4" />
    </Icon>
  );
}

export function MoonIcon(props: IconProps) {
  return (
    <Icon {...props}>
      <path d="M20 14.4A8.6 8.6 0 0 1 9.6 4 8.5 8.5 0 1 0 20 14.4" />
    </Icon>
  );
}

/** A circle with an inscribed bar: "this is not permitted", not "this is empty". */
export function ProhibitedIcon(props: IconProps) {
  return (
    <Icon {...props}>
      <circle cx="12" cy="12" r="8.75" />
      <path d="M5.8 5.8l12.4 12.4" />
    </Icon>
  );
}

/** The empty-set sign, drawn: the slash overshoots the circle, which is what separates it from
 *  `ProhibitedIcon`. Nothing here is forbidden; there is simply nothing here. */
export function EmptyIcon(props: IconProps) {
  return (
    <Icon {...props}>
      <circle cx="12" cy="12" r="8" />
      <path d="M18.5 4.5 5.5 19.5" />
    </Icon>
  );
}

export function CompassIcon(props: IconProps) {
  return (
    <Icon {...props}>
      <circle cx="12" cy="12" r="9.25" />
      <path d="m15.8 8.2-2 5.6-5.6 2 2-5.6z" />
    </Icon>
  );
}

/** The rating star, as a shape. `Rating` in `./rating.tsx` is what a reader should use, because a lone
 *  star is exported for legends and keys, not for scoring. */
export const STAR_PATH =
  "M12 3.4l2.65 5.37 5.93.86-4.29 4.18 1.01 5.9L12 16.92 6.7 19.71l1.01-5.9L3.42 9.63l5.93-.86z";

export function StarIcon(props: IconProps) {
  return (
    <Icon {...props}>
      <path d={STAR_PATH} />
    </Icon>
  );
}
