import { Button } from './ui'

export default function LoadMore({
  shown,
  total,
  loading,
  onClick,
}: {
  shown: number
  total: number
  loading?: boolean
  onClick: () => void
}) {
  if (total <= shown) {
    return (
      <p className="pt-1 text-center text-[0.74rem] text-muted">
        Showing all {total} {total === 1 ? 'record' : 'records'}.
      </p>
    )
  }
  return (
    <div className="flex flex-col items-center gap-2 pt-2">
      <Button variant="secondary" size="sm" loading={loading} onClick={onClick}>
        Load more
      </Button>
      <p className="text-[0.72rem] text-muted">
        Showing {shown} of {total}
      </p>
    </div>
  )
}
