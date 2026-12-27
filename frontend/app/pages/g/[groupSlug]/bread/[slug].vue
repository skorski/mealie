<template>
  <div />
</template>

<script setup lang="ts">
// The bread workbench is now the Baker panel on the normal recipe page. Old links keep their query (for example ?scale=).
definePageMeta({
  middleware: [
    to => navigateTo({ path: `/g/${to.params.groupSlug}/r/${to.params.slug}`, query: to.query, hash: to.hash }, { redirectCode: 301, replace: true }),
  ],
});
</script>
