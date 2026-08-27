import { QueryClient } from "@tanstack/react-query";

import { ApiError } from "@re/shared";

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      gcTime: 5 * 60_000,
      retry: (count, error) => {
        if (error instanceof ApiError && error.status < 500 && error.status !== 429) return false;
        return count < 2;
      },
      refetchOnWindowFocus: false,
    },
  },
});
