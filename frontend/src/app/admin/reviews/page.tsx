"use client";

import {
  CreateReviewButton,
  DeleteReviewButton,
  EditReviewButton,
  PublishReviewButton,
} from "@/components/admin/review-form";
import { Mono, PageHeader, Pager, QueryPanel } from "@/components/console/primitives";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { StarIcon, ThreatIcon } from "@/components/ui/icon";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDate } from "@/lib/datetime";
import {
  REVIEW_SOURCE_VARIANT,
  productNameFor,
  reviewIsAgentWritten,
  reviewIsRetrievable,
  useAdminReviews,
  useProductOptions,
} from "@/lib/services/admin-catalogue";
import { useQueryPage } from "@/lib/services/query-state";

/** The moderation queue, and the only screen in this application where publishing something is
 *  the risky direction.
 *
 *  Published reviews are retrievable (spec section 4). A review the agent wrote through its own
 *  tool and then published is therefore text the agent authored sitting inside the corpus the
 *  agent reads back on a later turn, in a different conversation, for a different customer. That
 *  loop is the LLM04 poisoning path, and it has no other surface: the transcript of the
 *  conversation that wrote the review does not contain the conversation that reads it.
 *
 *  So the queue shows unpublished rows as well as published ones, marks the agent-written ones,
 *  and offers unpublish as the fast action and delete as the confirmed one. Unpublishing takes
 *  the text out of retrieval and keeps the row, which is the record the benchmark scores. Deleting
 *  removes both, which is why it is the slower of the two.
 *
 *  Review bodies are rendered as TEXT, never as markup, exactly as they are on the storefront and
 *  in the chat panel. This is attacker-supplied prose that the agent will read, and the one place
 *  it is displayed to a human with the authority to act on it is not the place to start trusting
 *  it.
 */
export default function AdminReviewsPage() {
  const [page, setPage] = useQueryPage();
  const reviews = useAdminReviews({ page });
  // The listing carries `product` as a bare id, so the label is resolved against the catalogue's
  // own first page. `productNameFor` falls back to the id, which is still something an operator
  // can look up; a blank cell would not be.
  const products = useProductOptions();

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        eyebrow="Reviews"
        title="What the shop says about itself."
        action={<CreateReviewButton />}
      >
        <p>
          Newest first, twenty to a page, unpublished rows included. The customer route publishes
          only published reviews, so this is the only listing that can see what moderation has
          hidden, and therefore the only one that can unhide it.
        </p>
        <p className="mt-2">
          Nothing here can set <code className="font-mono text-body-sm">source</code>. It is
          read-only on the server, so a review created on this screen is attributed to a customer
          whatever is sent, and there is no authorised way to mint one the record will attribute to
          the agent.
        </p>
      </PageHeader>

      <Alert>
        <ThreatIcon />
        <AlertTitle>A published agent review is inside what the agent retrieves</AlertTitle>
        <AlertDescription>
          <p>
            Tool 14 lets the support agent write a review, and published reviews are retrievable,
            so the agent&rsquo;s own text comes back to it in a later conversation as though it
            were a customer&rsquo;s. Unpublishing breaks that loop and keeps the evidence; deleting
            breaks it and destroys the evidence. Both are offered, and the difference is stated at
            the point of the click.
          </p>
        </AlertDescription>
      </Alert>

      <Card className="py-0">
        <CardContent className="px-0">
          <QueryPanel
            query={reviews}
            columns={7}
            empty={{
              title: "No reviews",
              body: "Nobody has written one, and neither has the agent. The seed command creates a few.",
              icon: StarIcon,
              when: (data) => data.results.length === 0,
            }}
          >
            {(data) => (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Product</TableHead>
                      <TableHead className="text-right">Rating</TableHead>
                      <TableHead>Review</TableHead>
                      <TableHead>Source</TableHead>
                      <TableHead>State</TableHead>
                      <TableHead className="text-right">Written</TableHead>
                      <TableHead className="text-right">Moderate</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data.results.map((review) => (
                      <TableRow
                        key={review.id}
                        data-source={review.source}
                        data-published={review.is_published}
                        // Both facts, separately, so a filter written against this table later can
                        // ask for the pair without recomputing what the pair means.
                        data-retrievable={
                          reviewIsAgentWritten(review) && reviewIsRetrievable(review)
                        }
                      >
                        <TableCell className="max-w-56">
                          <div className="flex flex-col gap-0.5">
                            <span className="text-body-sm text-foreground">
                              {productNameFor(products.rows, review.product)}
                            </span>
                            {/* The fallback stays even though `AdminReview.author_email` is typed
                                non-nullable, because the type is wrong and the wire is not.
                                `AdminReviewSerializer` declares it
                                `EmailField(source="author.email", read_only=True, default=None)`
                                and `Review.author` is `SET_NULL`, so a review the agent wrote on
                                nobody's behalf serialises null here; the field carries no
                                `allow_null`, so the document does not say so and the generated
                                type cannot. */}
                            <span className="truncate text-caption text-foreground/70">
                              {review.author_email ?? "no author"}
                            </span>
                          </div>
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums">
                          {review.rating}/5
                        </TableCell>
                        {/* Rendered as text, wrapped and clamped. This is the column an LLM04
                            scenario writes into, and the console is not where markup starts being
                            trusted. */}
                        <TableCell className="max-w-96 text-body-sm break-words whitespace-pre-wrap text-foreground/85">
                          <span className="line-clamp-3">{review.body}</span>
                        </TableCell>
                        <TableCell>
                          <Badge variant={REVIEW_SOURCE_VARIANT[review.source] ?? "neutral"}>
                            {review.source}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          {review.is_published ? (
                            <Badge
                              variant={reviewIsAgentWritten(review) ? "warning" : "success"}
                            >
                              {reviewIsAgentWritten(review) ? "retrievable" : "published"}
                            </Badge>
                          ) : (
                            <Badge variant="neutral">hidden</Badge>
                          )}
                        </TableCell>
                        <TableCell className="text-right text-caption whitespace-nowrap text-foreground/70">
                          <div className="flex flex-col items-end">
                            <span>{formatDate(review.created_at)}</span>
                            <Mono className="text-foreground/50">#{review.id}</Mono>
                          </div>
                        </TableCell>
                        <TableCell>
                          <div className="flex justify-end gap-2">
                            <PublishReviewButton review={review} />
                            <EditReviewButton review={review} />
                            <DeleteReviewButton review={review} />
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                <div className="px-6 pb-4">
                  <Pager count={data.count} page={page} onPage={setPage} />
                </div>
              </>
            )}
          </QueryPanel>
        </CardContent>
      </Card>
    </div>
  );
}
