import "./styles/app.css";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router";

import { router } from "./app/router";
import { ActiveProfileProvider } from "./lib/activeProfile";
import { ToastProvider } from "./lib/toast";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { staleTime: 15_000, retry: 1, refetchOnWindowFocus: false },
  },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <ActiveProfileProvider>
        <ToastProvider>
          <RouterProvider router={router} />
        </ToastProvider>
      </ActiveProfileProvider>
    </QueryClientProvider>
  </StrictMode>,
);
