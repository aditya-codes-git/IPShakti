import { AlertDialog } from 'radix-ui';
import { LoaderCircle } from 'lucide-react';
import { Button } from '@/components/ui/button';

export function DeleteChatDialog({ title, busy, error, onCancel, onDelete, onReturnFocus }: {
  title: string | null; busy: boolean; error: string; onCancel: () => void;
  onDelete: () => void; onReturnFocus: () => void;
}) {
  return <AlertDialog.Root open={title !== null} onOpenChange={open => { if (!open && !busy) onCancel(); }}>
    <AlertDialog.Portal>
      <AlertDialog.Overlay className="delete-dialog-overlay"/>
      <AlertDialog.Content className="delete-dialog" onEscapeKeyDown={event => { if (busy) event.preventDefault(); }} onCloseAutoFocus={event => { event.preventDefault(); onReturnFocus(); }}>
        <AlertDialog.Title className="delete-dialog-title">Delete this chat?</AlertDialog.Title>
        <AlertDialog.Description className="delete-dialog-description">This will permanently delete <strong>{title}</strong> and its messages.</AlertDialog.Description>
        {error && <p className="auth-notice" role="alert">{error}</p>}
        <div className="delete-dialog-actions">
          <AlertDialog.Cancel asChild><Button variant="outline" disabled={busy}>Cancel</Button></AlertDialog.Cancel>
          <Button disabled={busy} onClick={onDelete}>{busy && <LoaderCircle size={16} className="spin"/>}{busy ? 'Deleting…' : 'Delete chat'}</Button>
        </div>
      </AlertDialog.Content>
    </AlertDialog.Portal>
  </AlertDialog.Root>;
}
