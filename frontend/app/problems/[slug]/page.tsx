import type { Metadata } from "next";

import { ProblemView } from "@/components/problem-view";
import { getProblem } from "@/lib/get-problem";

type Props = PageProps<"/problems/[slug]">;

async function pathOf({ params }: Props) {
  return `/problems/${encodeURIComponent((await params).slug)}`;
}

export async function generateMetadata(props: Props): Promise<Metadata> {
  return { title: (await getProblem(await pathOf(props))).title };
}

export default async function ProblemPage(props: Props) {
  const path = await pathOf(props);
  return <ProblemView problem={await getProblem(path)} path={path} />;
}
