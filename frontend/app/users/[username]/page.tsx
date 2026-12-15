import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { Balloon } from "@/components/balloon";
import { DifficultyLabel } from "@/components/labels";
import { LocalTime } from "@/components/local-time";
import { colorForSlug } from "@/lib/balloon";
import { ApiError, apiGet } from "@/lib/server-api";
import type { Profile } from "@/lib/types";

type Props = PageProps<"/users/[username]">;

const getProfile = cache(async (username: string): Promise<Profile> => {
  try {
    return await apiGet(`/users/${encodeURIComponent(username)}`);
  } catch (error) {
    if (error instanceof ApiError && [404, 422].includes(error.status)) notFound();
    throw error;
  }
});

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: (await getProfile(decodeURIComponent((await params).username))).username };
}

export default async function ProfilePage({ params }: Props) {
  const profile = await getProfile(decodeURIComponent((await params).username));
  const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? "" : "s"}`;
  return (
    <div className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-6">
      <h1 className="text-3xl break-words">{profile.username}</h1>
      <p className="mt-1 text-muted">
        Here since <LocalTime iso={profile.joined_at} dateOnly />.{" "}
        {plural(profile.submissions, "submission")}, {plural(profile.contests, "contest")}.
      </p>

      <dl className="panel mt-6 grid grid-cols-3 divide-x divide-line">
        {profile.by_difficulty.map(({ difficulty, solved, total }) => (
          <div key={difficulty} className="px-4 py-4 first:pl-0">
            <dt className="text-sm text-muted">
              <DifficultyLabel difficulty={difficulty} />
            </dt>
            <dd className="mt-1 tabular-nums">
              <span className="text-3xl font-extrabold">{solved}</span>{" "}
              <span className="text-muted">of {total}</span>
            </dd>
          </div>
        ))}
      </dl>

      <h2 className="mt-10 text-xl font-extrabold">
        {profile.solved.length > 0 ? plural(profile.solved.length, "balloon") : "Balloons"}
      </h2>
      {profile.solved.length > 0 ? (
        <ul className="panel mt-3 divide-y divide-line">
          {profile.solved.map((problem) => (
            <li key={problem.slug}>
              <Link
                href={`/problems/${problem.slug}`}
                className="flex flex-wrap items-center gap-x-4 gap-y-1 py-3 hover:bg-sunken"
              >
                <Balloon color={colorForSlug(problem.slug)} progress="solved" />
                <span className="min-w-0 flex-1 font-bold break-words">{problem.title}</span>
                <span className="w-20 text-sm">
                  <DifficultyLabel difficulty={problem.difficulty} />
                </span>
                <span className="w-24 text-right text-sm text-muted">
                  <LocalTime iso={problem.solved_at} dateOnly />
                </span>
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="panel mt-3 py-10 text-center text-muted">No problems solved yet.</p>
      )}
    </div>
  );
}
