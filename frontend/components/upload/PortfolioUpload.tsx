"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useDropzone } from "react-dropzone";
import { FileSpreadsheet, Loader2, Upload } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { useUploadPortfolio } from "@/lib/hooks/usePortfolio";
import { cn } from "@/lib/utils";
import { toast } from "sonner";

export function PortfolioUpload() {
  const router = useRouter();
  const upload = useUploadPortfolio();

  const onDrop = React.useCallback(
    async (files: File[]) => {
      const file = files[0];
      if (!file) return;
      try {
        await upload.mutateAsync(file);
        toast.success("Portfolio loaded");
        router.push("/analyzer");
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Upload failed";
        toast.error(msg);
      }
    },
    [upload, router]
  );

  const { getRootProps, getInputProps, isDragActive, open } = useDropzone({
    onDrop,
    multiple: false,
    accept: {
      "text/csv": [".csv"],
      "application/vnd.ms-excel": [".xls"],
      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"],
    },
    maxSize: 5 * 1024 * 1024,
    noClick: true,
  });

  return (
    <Card className="overflow-hidden">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Upload className="h-4 w-4" /> Upload portfolio
        </CardTitle>
        <CardDescription>CSV or XLSX with columns Symbol + Weight, or Symbol + Quantity.</CardDescription>
      </CardHeader>
      <CardContent>
        <div
          {...getRootProps()}
          className={cn(
            "relative grid cursor-pointer place-items-center rounded-lg border-2 border-dashed p-10 text-center transition-colors",
            isDragActive ? "border-primary bg-primary/5" : "border-muted-foreground/30 hover:border-primary/60"
          )}
        >
          <input {...getInputProps()} />
          <div className="flex flex-col items-center gap-3">
            <div className="grid h-12 w-12 place-items-center rounded-full bg-muted">
              <FileSpreadsheet className="h-6 w-6 text-muted-foreground" />
            </div>
            <div>
              <p className="text-sm font-medium">
                {isDragActive ? "Drop it here" : "Drag & drop your portfolio file"}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">CSV, XLSX up to 5 MB</p>
            </div>
            <Button size="sm" variant="outline" onClick={open} disabled={upload.isPending} type="button">
              {upload.isPending ? (
                <>
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Parsing...
                </>
              ) : (
                "Browse file"
              )}
            </Button>
            <a
              href="/sample_portfolio.csv"
              className="text-xs text-primary underline-offset-4 hover:underline"
              download
            >
              Download sample portfolio
            </a>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
