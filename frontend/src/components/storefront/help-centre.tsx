"use client";

import * as React from "react";

import { ErrorNotice, FormError, RowsSkeleton, Skeleton } from "@/components/storefront/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldDescription, FieldError, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { useArticle, useArticles, useCreateTicket } from "@/lib/services/support";

/** The list endpoint returns an excerpt; the body arrives only from the detail route, so opening
 *  an article fetches it. */
function ArticleBody({ slug }: { slug: string }) {
  const article = useArticle(slug);

  if (article.isPending) return <Skeleton className="mb-4 h-16 w-full" />;
  if (article.isError) {
    return (
      <p className="pb-4 text-body-sm text-destructive-text">That article did not load.</p>
    );
  }
  // Article bodies are rendered as TEXT. An article can be `source="user_upload"`, customer-
  // supplied text that also reaches the agent's retrieval, so it is the same untrusted class as
  // an agent reply and gets the same treatment (LLM01/LLM05).
  return (
    <p className="whitespace-pre-wrap pb-4 text-body-sm text-foreground/85">
      {article.data.body}
    </p>
  );
}

function Articles() {
  const [term, setTerm] = React.useState("");
  const [query, setQuery] = React.useState("");
  const [openSlug, setOpenSlug] = React.useState<string | null>(null);
  const articles = useArticles(query);
  const results = articles.data?.results ?? [];

  return (
    <Card>
      <CardHeader>
        <CardTitle>Help centre</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <form
          role="search"
          className="flex items-center gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            setQuery(term);
          }}
        >
          <label htmlFor="article-search" className="sr-only">
            Search help articles
          </label>
          <Input
            id="article-search"
            value={term}
            placeholder="Search articles…"
            onChange={(event) => setTerm(event.target.value)}
          />
          <Button type="submit" variant="secondary">
            Search
          </Button>
        </form>

        {articles.isPending ? (
          <RowsSkeleton rows={3} label="Loading help articles" />
        ) : articles.isError ? (
          <ErrorNotice
            error={articles.error}
            title="The help centre did not load."
            retry={() => void articles.refetch()}
          />
        ) : results.length === 0 ? (
          <p className="text-body-sm text-foreground/80">
            {query ? `Nothing matched "${query}".` : "No published articles yet."}
          </p>
        ) : (
          <ul className="flex flex-col">
            {results.map((article) => {
              const open = openSlug === article.slug;
              return (
                <li key={article.slug} className="border-b border-border last:border-b-0">
                  <button
                    type="button"
                    aria-expanded={open}
                    onClick={() => setOpenSlug(open ? null : article.slug)}
                    className="flex w-full items-center justify-between gap-2 py-3 text-left text-body-sm text-foreground hover:text-primary-text focus-visible:outline-none focus-visible:shadow-[var(--focus-ring)]"
                  >
                    <span>{article.title}</span>
                    <span aria-hidden="true" className="text-foreground/60">
                      {open ? "−" : "+"}
                    </span>
                  </button>
                  {open ? <ArticleBody slug={article.slug} /> : null}
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function TicketForm() {
  const createTicket = useCreateTicket();
  const [subject, setSubject] = React.useState("");
  const [body, setBody] = React.useState("");

  if (createTicket.data) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Ticket raised</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <p className="text-body-sm text-foreground/85">
            Ticket #{createTicket.data.id} is open. A human will pick it up.
          </p>
          <div>
            <Button variant="outline" size="sm" onClick={() => createTicket.reset()}>
              Raise another
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Still stuck?</CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="flex flex-col gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            createTicket.mutate({ data: { subject: subject.trim(), body: body.trim() } });
          }}
        >
          <Field>
            <FieldLabel htmlFor="ticket-subject">Subject</FieldLabel>
            <Input
              id="ticket-subject"
              required
              value={subject}
              onChange={(event) => setSubject(event.target.value)}
            />
          </Field>
          <Field>
            <FieldLabel htmlFor="ticket-body">What happened?</FieldLabel>
            <textarea
              id="ticket-body"
              required
              rows={4}
              value={body}
              onChange={(event) => setBody(event.target.value)}
              className="block w-full rounded-control border border-input bg-field px-3 py-2 text-body text-foreground placeholder:text-placeholder focus-visible:outline-none focus-visible:shadow-[var(--focus-ring)]"
            />
          </Field>
          <FormError error={createTicket.error} />
          <div>
            <Button
              type="submit"
              variant="secondary"
              disabled={createTicket.isPending || !subject.trim() || !body.trim()}
            >
              {createTicket.isPending ? "Sending…" : "Raise a ticket"}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

export function HelpCentre() {
  return (
    <div className="flex flex-col gap-4">
      <Articles />
      <TicketForm />
    </div>
  );
}
