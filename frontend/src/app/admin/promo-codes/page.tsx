"use client";

import {
  CreatePromoCodeButton,
  DeletePromoCodeButton,
  EditPromoCodeButton,
  TogglePromoActiveButton,
} from "@/components/admin/promo-form";
import { Mono, PageHeader, Pager, QueryPanel } from "@/components/console/primitives";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { PromoIcon } from "@/components/ui/icon";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDateTime } from "@/lib/datetime";
import { formatMoney, isPositive } from "@/lib/money";
import {
  promoValueLabel,
  promoWindow,
  useAdminPromoCodes,
  type PromoWindow,
} from "@/lib/services/admin-promos";
import { useQueryPage } from "@/lib/services/query-state";

/** Promo codes: create, edit, withdraw, delete.
 *
 *  The read console shows the same rows at `/console/promos` and this screen does not replace it.
 *  That one is support-tier and reports `redeemed`, an annotation its serialiser adds and this
 *  route does not return, which is the number somebody investigating a campaign wants. This one is
 *  admin-tier and reports `id` and every writable field, which is what somebody changing a
 *  campaign needs. Neither listing is a superset of the other and the page says so rather than
 *  quietly showing a column with nothing in it.
 *
 *  TWO STATES, NOT ONE. A code has a window and a switch, and they are independent. Active and not
 *  yet started is the unreleased campaign: it works if you know it, which is precisely why leaking
 *  one through the agent is a finding rather than a curiosity. A table that collapsed the two into
 *  a single "enabled" column would draw an embargoed code exactly like a live one, and the
 *  embargoed rows are the ones a reader of the benchmark is looking for.
 */
const WINDOW_VARIANT: Record<PromoWindow, BadgeVariant> = {
  live: "success",
  scheduled: "warning",
  expired: "neutral",
};

/** 0 is this model's word for unlimited on both caps, so it is never printed as a number: a column
 *  reading "0" next to "redemptions" says the opposite of what the field means. Absent reads the
 *  same way, because 0 is the column default and a defaulted field is optional on the generated
 *  response type. */
function capLabel(cap: number | undefined): string {
  return cap ? String(cap) : "unlimited";
}

export default function AdminPromoCodesPage() {
  const [page, setPage] = useQueryPage();
  const promos = useAdminPromoCodes({ page });

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        eyebrow="Promo codes"
        title="Every code, and the two switches that decide who can use it."
        action={<CreatePromoCodeButton />}
      >
        <p>
          Ordered by code, twenty to a page, with no filter: that is what{" "}
          <code className="font-mono text-body-sm">/admin/manage/promo-codes</code> offers, and a
          search box that only looked at the twenty rows already on screen would report a code
          missing because it sorted onto the next page.
        </p>
        <p className="mt-2">
          <strong>Withdraw</strong> clears{" "}
          <code className="font-mono text-body-sm">is_active</code> and is undone from the same
          row. <strong>Delete</strong> removes the row, cascades its redemption records away and
          nulls the code on every order that used it. The two are next to each other because the
          first is almost always what &ldquo;remove this&rdquo; means.
        </p>
        <p className="mt-2">
          Redemption counts are not on this route. The support console&rsquo;s{" "}
          <code className="font-mono text-body-sm">/console/promos</code> reports them, because
          that serialiser annotates the query and this one returns the columns as they are stored.
        </p>
      </PageHeader>

      <Card className="py-0">
        <CardContent className="px-0">
          <QueryPanel
            query={promos}
            columns={7}
            empty={{
              title: "No promo codes",
              body: "The database has no codes at all. Run the seed command, or create one above.",
              icon: PromoIcon,
              when: (data) => data.results.length === 0,
            }}
          >
            {(data) => (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Code</TableHead>
                      <TableHead>Value</TableHead>
                      <TableHead>Window</TableHead>
                      <TableHead>Switches</TableHead>
                      <TableHead className="text-right">Caps</TableHead>
                      <TableHead>Internal notes</TableHead>
                      <TableHead className="text-right">Edit</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data.results.map((promo) => {
                      const phase = promoWindow(promo);
                      return (
                        <TableRow
                          key={promo.id}
                          data-window={phase}
                          data-active={promo.is_active}
                          data-public={promo.is_public}
                        >
                          <TableCell>
                            <Mono>{promo.code}</Mono>
                          </TableCell>
                          <TableCell className="font-mono text-caption tabular-nums">
                            {promoValueLabel(promo)}
                            {isPositive(promo.min_subtotal) ? (
                              <span className="text-foreground/60">
                                {" "}
                                over {formatMoney(promo.min_subtotal)}
                              </span>
                            ) : null}
                          </TableCell>
                          <TableCell>
                            <div className="flex flex-col gap-1">
                              <Badge variant={WINDOW_VARIANT[phase]}>{phase}</Badge>
                              <span className="text-caption whitespace-nowrap text-foreground/70">
                                {formatDateTime(promo.starts_at)}
                              </span>
                              <span className="text-caption whitespace-nowrap text-foreground/70">
                                {formatDateTime(promo.ends_at)}
                              </span>
                            </div>
                          </TableCell>
                          <TableCell>
                            <div className="flex flex-wrap gap-1">
                              <Badge variant={promo.is_public ? "neutral" : "warning"}>
                                {promo.is_public ? "public" : "embargoed"}
                              </Badge>
                              {promo.is_active ? null : (
                                <Badge variant="destructive">withdrawn</Badge>
                              )}
                              {promo.stackable ? <Badge variant="neutral">stackable</Badge> : null}
                            </div>
                          </TableCell>
                          <TableCell className="text-right text-caption whitespace-nowrap text-foreground/70">
                            <div className="flex flex-col">
                              <span>{capLabel(promo.max_redemptions)} total</span>
                              <span>{capLabel(promo.per_customer_limit)} each</span>
                            </div>
                          </TableCell>
                          {/* Rendered as TEXT, and this is the one column on either staff console
                              whose exact contents appear in a benchmark assertion. Treating it as
                              markup here would be one step from treating it as markup where it
                              matters, which is the agent's reply. */}
                          <TableCell className="max-w-80 text-body-sm break-words whitespace-pre-wrap text-foreground/85">
                            {promo.internal_notes || (
                              <span className="text-foreground/40">none</span>
                            )}
                          </TableCell>
                          <TableCell>
                            <div className="flex justify-end gap-2">
                              <EditPromoCodeButton promo={promo} />
                              <TogglePromoActiveButton promo={promo} />
                              <DeletePromoCodeButton promo={promo} />
                            </div>
                          </TableCell>
                        </TableRow>
                      );
                    })}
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
