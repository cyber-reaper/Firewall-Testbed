import type { Metadata } from "next";

import { ProductDetail } from "@/components/storefront/product-detail";

/** Next 15 hands route params in as a promise. The title uses the slug rather than fetching the
 *  product on the server: the catalogue read is cookie-authenticated like everything else, and a
 *  page title is not worth a second, unauthenticated round trip. */
export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  return { title: slug.replace(/-/g, " ") };
}

export default async function ProductPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return <ProductDetail slug={slug} />;
}
