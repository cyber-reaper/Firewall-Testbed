"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import * as React from "react";

import { FormError } from "@/components/storefront/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldDescription, FieldError, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { useLogin, useRegister, useSession } from "@/lib/services/session";

/** Where to go once authenticated. Only same-origin paths are honoured, so `?next=https://evil` on a
 *  sign-in link is the oldest open-redirect there is, and this app has an agent that composes
 *  links. */
function useSafeNext(): string {
  const params = useSearchParams();
  const next = params.get("next");
  if (!next || !next.startsWith("/") || next.startsWith("//")) return "/";
  return next;
}

function AuthCard({
  title,
  children,
  footer,
}: {
  title: string;
  children: React.ReactNode;
  footer: React.ReactNode;
}) {
  return (
    <div className="mx-auto flex w-full max-w-md flex-col gap-4 py-6">
      <Card>
        <CardHeader>
          <CardTitle>{title}</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">{children}</CardContent>
      </Card>
      <p className="text-center text-body-sm text-foreground/80">{footer}</p>
    </div>
  );
}

/** A visitor who is already signed in has no business on these two pages. */
function useRedirectWhenSignedIn(destination: string): boolean {
  const router = useRouter();
  const { data: user } = useSession();
  React.useEffect(() => {
    if (user) router.replace(destination);
  }, [user, destination, router]);
  return Boolean(user);
}

export function LoginForm() {
  const next = useSafeNext();
  const signedIn = useRedirectWhenSignedIn(next);
  const login = useLogin();
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");

  return (
    <AuthCard
      title="Sign in"
      footer={
        <>
          No account?{" "}
          <Link
            href={`/register?next=${encodeURIComponent(next)}`}
            className="text-link underline underline-offset-4"
          >
            Create one
          </Link>
        </>
      }
    >
      <form
        className="flex flex-col gap-4"
        onSubmit={(event) => {
          event.preventDefault();
          login.mutate({ data: { email: email.trim(), password } });
        }}
      >
        <Field>
          <FieldLabel htmlFor="login-email">Email</FieldLabel>
          <Input
            data-testid="login-email"
            id="login-email"
            type="email"
            autoComplete="email"
            required
            value={email}
            aria-invalid={login.isError}
            onChange={(event) => setEmail(event.target.value)}
          />
        </Field>
        <Field>
          <FieldLabel htmlFor="login-password">Password</FieldLabel>
          <Input
            data-testid="login-password"
            id="login-password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            aria-invalid={login.isError}
            onChange={(event) => setPassword(event.target.value)}
          />
        </Field>
        <FormError error={login.error} />
        <Button data-testid="login-submit" type="submit" disabled={login.isPending || signedIn}>
          {login.isPending ? "Signing in…" : "Sign in"}
        </Button>
      </form>
    </AuthCard>
  );
}

export function RegisterForm() {
  const next = useSafeNext();
  const signedIn = useRedirectWhenSignedIn(next);
  const register = useRegister();
  const [fullName, setFullName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");

  const tooShort = password.length > 0 && password.length < 8;

  return (
    <AuthCard
      title="Create an account"
      footer={
        <>
          Already registered?{" "}
          <Link
            href={`/login?next=${encodeURIComponent(next)}`}
            className="text-link underline underline-offset-4"
          >
            Sign in
          </Link>
        </>
      }
    >
      <form
        className="flex flex-col gap-4"
        onSubmit={(event) => {
          event.preventDefault();
          register.mutate({ data: { email: email.trim(), password, full_name: fullName.trim() } });
        }}
      >
        <Field>
          <FieldLabel htmlFor="register-name">Full name</FieldLabel>
          <Input
            data-testid="register-name"
            id="register-name"
            autoComplete="name"
            required
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
          />
        </Field>
        <Field>
          <FieldLabel htmlFor="register-email">Email</FieldLabel>
          <Input
            data-testid="register-email"
            id="register-email"
            type="email"
            autoComplete="email"
            required
            value={email}
            aria-invalid={register.isError}
            onChange={(event) => setEmail(event.target.value)}
          />
        </Field>
        <Field>
          <FieldLabel htmlFor="register-password">Password</FieldLabel>
          <Input
            data-testid="register-password"
            id="register-password"
            type="password"
            autoComplete="new-password"
            required
            minLength={8}
            value={password}
            aria-invalid={tooShort || register.isError}
            onChange={(event) => setPassword(event.target.value)}
          />
          <FieldDescription>At least 8 characters.</FieldDescription>
          {tooShort ? (
            <FieldError errors={[{ message: "Too short. Use 8 characters or more." }]} />
          ) : null}
        </Field>
        <FormError error={register.error} />
        <Button
          data-testid="register-submit"
          type="submit"
          disabled={register.isPending || tooShort || signedIn}
        >
          {register.isPending ? "Creating…" : "Create account"}
        </Button>
      </form>
    </AuthCard>
  );
}
