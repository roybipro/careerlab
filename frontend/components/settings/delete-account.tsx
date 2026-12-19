"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { TriangleAlert } from "lucide-react";
import { useCallback, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { GOOGLE_ENABLED, GoogleButton } from "@/components/google-sign-in";
import { TextField } from "@/components/text-field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { api, applyServerErrors } from "@/lib/api";
import { useCurrentUser } from "@/lib/auth";
import { hardNavigate } from "@/lib/navigation";
import { markSessionEnding } from "@/lib/query";

const schema = z.object({
  confirm_email: z.string().trim().min(1, "Enter your email address to confirm").max(254, "At most 254 characters"),
  // Optional here: accounts that sign in with Google confirm with Google instead.
  password: z.string().max(128, "At most 128 characters"),
});
type Values = z.infer<typeof schema>;
type DeleteBody = { confirm_email: string; password?: string; google_credential?: string };

export function DeleteAccount() {
  const queryClient = useQueryClient();
  const user = useCurrentUser();
  const [open, setOpen] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    setError,
    reset,
    trigger,
    getValues,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { confirm_email: "", password: "" },
  });

  const remove = useMutation({
    mutationFn: (body: DeleteBody) => api<void>("/auth/delete-account", { method: "POST", body }),
    onSuccess: () => {
      markSessionEnding();
      queryClient.clear();
      hardNavigate("/login");
    },
    onError: (e) => setFormError(applyServerErrors(e, setError, ["confirm_email", "password"])),
  });
  const { mutate } = remove;

  // Google confirms the account in place of a password, after the email is checked.
  const confirmWithGoogle = useCallback(
    async (credential: string) => {
      setFormError(null);
      if (!(await trigger("confirm_email"))) return;
      mutate({ confirm_email: getValues("confirm_email").trim(), google_credential: credential });
    },
    [getValues, mutate, trigger],
  );

  const busy = remove.isPending || remove.isSuccess;

  function handleOpenChange(next: boolean) {
    if (busy && !next) return;
    setOpen(next);
    if (!next) {
      setFormError(null);
      reset({ confirm_email: "", password: "" });
    }
  }

  return (
    <Card className="border-destructive/30">
      <CardHeader>
        <CardTitle className="text-destructive [&>svg]:text-destructive">
          <TriangleAlert aria-hidden="true" />
          Delete account
        </CardTitle>
        <CardDescription>
          Permanently remove your CareerLab account and all saved applications, opportunities, interviews, projects, contacts, notes and
          reminders.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <Button type="button" variant="destructive" onClick={() => handleOpenChange(true)}>
          Delete account...
        </Button>
      </CardContent>

      <Dialog open={open} onOpenChange={handleOpenChange}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Delete your account?</DialogTitle>
            <DialogDescription>
              This permanently deletes your profile, job applications, research opportunities, interview rounds, research projects, contacts,
              notes and reminders. This action cannot be undone.
            </DialogDescription>
          </DialogHeader>
          {user.data?.email ? (
            <p className="text-sm text-muted-foreground">
              Signed in as <strong className="font-medium text-foreground">{user.data.email}</strong>. Enter this email address and your
              password below to confirm.
            </p>
          ) : null}
          <form
            noValidate
            method="post"
            action="/settings"
            className="space-y-4"
            onSubmit={handleSubmit((values) => {
              setFormError(null);
              if (!values.password) {
                setError("password", {
                  type: "required",
                  message: GOOGLE_ENABLED
                    ? "Enter your password, or confirm with Google below"
                    : "Enter your password to confirm",
                });
                return;
              }
              mutate(values);
            })}
          >
            {formError ? (
              <Alert variant="destructive">
                <AlertDescription>{formError}</AlertDescription>
              </Alert>
            ) : null}
            <TextField
              label="Confirm your email"
              type="email"
              autoComplete="off"
              autoFocus
              required
              error={errors.confirm_email?.message}
              {...register("confirm_email")}
            />
            <TextField
              label="Password"
              type="password"
              autoComplete="current-password"
              error={errors.password?.message}
              {...register("password")}
            />
            <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
              <Button type="button" variant="outline" onClick={() => handleOpenChange(false)} disabled={busy}>
                Cancel
              </Button>
              <Button type="submit" variant="destructive" disabled={busy}>
                {remove.isPending ? "Deleting..." : "Permanently delete account"}
              </Button>
            </div>
          </form>
          {GOOGLE_ENABLED ? (
            <div className="space-y-3" aria-disabled={busy || undefined}>
              <div className="flex items-center gap-3 text-xs text-muted-foreground">
                <span className="h-px flex-1 bg-border" />
                Signed up with Google? Confirm with Google instead
                <span className="h-px flex-1 bg-border" />
              </div>
              <div className={busy ? "pointer-events-none opacity-50" : undefined}>
                <GoogleButton onCredential={confirmWithGoogle} text="continue_with" />
              </div>
            </div>
          ) : null}
        </DialogContent>
      </Dialog>
    </Card>
  );
}
