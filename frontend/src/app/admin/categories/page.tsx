"use client";

import {
  CreateCategoryButton,
  DeleteCategoryButton,
  EditCategoryButton,
} from "@/components/admin/category-form";
import { Mono, PageHeader, Pager, QueryPanel } from "@/components/console/primitives";
import { Card, CardContent } from "@/components/ui/card";
import { CatalogueIcon } from "@/components/ui/icon";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDate } from "@/lib/datetime";
import { useAdminCategories } from "@/lib/services/admin-catalogue";
import { useQueryPage } from "@/lib/services/query-state";

/** Categories: the smallest resource on this surface, and the one with the sharpest edge.
 *
 *  It has no product count, because `AdminCategorySerializer` does not annotate one, and this
 *  screen does not invent one by counting the products page in the browser: with the catalogue
 *  paginated at twenty that would report zero products for a category whose products all sorted
 *  onto page two, which is worse than showing nothing.
 *
 *  It is also the one resource here where delete can fail for a reason the API does not explain.
 *  `Product.category` is `on_delete=PROTECT`, the view does not catch the `ProtectedError`, and
 *  the request comes back 500 with no `detail` string. The confirmation says the rule before the
 *  click for that reason. The constraint is correct; it is the reporting that is thin.
 */
export default function AdminCategoriesPage() {
  const [page, setPage] = useQueryPage();
  const categories = useAdminCategories({ page });

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        eyebrow="Categories"
        title="What the catalogue is divided into."
        action={<CreateCategoryButton />}
      >
        <p>
          Three fields, and the slug is the one that leaves this console: the storefront filters
          with <code className="font-mono text-body-sm">/products?category=&lt;slug&gt;</code>, so
          renaming a category is cosmetic and re-slugging it breaks whatever linked to it.
        </p>
        <p className="mt-2">
          A category cannot be deleted while a product still points at it. That is a database
          constraint rather than a check in this screen, and the API reports it as a bare server
          error, so move the products first.
        </p>
      </PageHeader>

      <Card className="py-0">
        <CardContent className="px-0">
          <QueryPanel
            query={categories}
            columns={4}
            empty={{
              title: "No categories",
              body: "Products need one, so this is the first thing to create.",
              icon: CatalogueIcon,
              when: (data) => data.results.length === 0,
            }}
          >
            {(data) => (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Name</TableHead>
                      <TableHead>Slug</TableHead>
                      <TableHead className="text-right">Created</TableHead>
                      <TableHead className="text-right">Edit</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data.results.map((category) => (
                      <TableRow key={category.id} data-slug={category.slug}>
                        <TableCell className="text-body text-foreground">
                          {category.name}
                        </TableCell>
                        <TableCell>
                          <Mono className="text-foreground/70">{category.slug}</Mono>
                        </TableCell>
                        <TableCell className="text-right text-caption whitespace-nowrap text-foreground/70">
                          {formatDate(category.created_at)}
                        </TableCell>
                        <TableCell>
                          <div className="flex justify-end gap-2">
                            <EditCategoryButton category={category} />
                            <DeleteCategoryButton category={category} />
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
