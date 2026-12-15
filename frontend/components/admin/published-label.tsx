export function PublishedLabel({ published }: { published: boolean }) {
  return published ? (
    <span className="text-sm text-good">Published</span>
  ) : (
    <span className="text-sm text-warn">Draft</span>
  );
}
