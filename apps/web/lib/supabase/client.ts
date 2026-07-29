export function createClient() {
  return {
    from: (table: string) => ({
      select: (fields: string) => ({
        eq: (field: string, value: string) => ({
          single: async () => ({ data: {} }),
          limit: () => ({ maybeSingle: async () => ({ data: {} }) })
        })
      })
    })
  } as any;
}

