import { ButtonLink } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="flex flex-col items-start gap-4 py-16">
      <span className="eyebrow text-primary-text">404</span>
      <h1 className="text-page-title text-foreground">That page is not here.</h1>
      <p className="text-body text-foreground/85">
        A foreign order answers 404 rather than 403 by design, so this can also mean the order
        exists and is not yours.
      </p>
      <ButtonLink href="/" variant="outline">
        Back to the shop
      </ButtonLink>
    </div>
  );
}
