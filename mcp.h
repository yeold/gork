/*
 * mcp.h -- Model Context Protocol client (stdio servers only).
 */

#ifndef GORK_MCP_H
#define GORK_MCP_H

#include "cJSON/cJSON.h"

/* Start every server in `path` (mcpServers JSON) and list its tools.
   Problems are reported on stderr and that server is skipped; a missing
   file just means no servers. */
void  mcp_start(const char *path);
void  mcp_stop(void);

int   mcp_tool_count(void);

/* Append every MCP tool definition to a request's "tools" array. */
int   mcp_add_tools(cJSON *tools);

/* Index of the tool the model calls `name`, or -1. */
int   mcp_find(const char *name);

/* The tool's "always approve" flag, seeded from autoApprove. */
int  *mcp_always(int i);

/* Call tool i.  Same contract as a builtin tool: malloc'd text, NULL when
   out of memory, *is_err set when the result reports a failure. */
char *mcp_call(int i, cJSON *input, int *is_err);

/* Server management (for TUI /mcp command) */
int   mcp_server_count(void);
const char *mcp_server_name(int si);
int   mcp_server_type(int si);        /* 0 = stdio, 1 = HTTP */
int   mcp_server_status(int si);      /* 0 = alive, 1 = dead */
const char *mcp_server_proto(int si); /* negotiated protocol version */
int   mcp_server_tool_count(int si);  /* tools from this server */
int   mcp_restart_server(int si);     /* stop and restart one server */
int   mcp_restart_all(void);          /* stop and restart all from config */

/* Client features a server may ask gork for.  main.c supplies them: it owns
   the model, the confinement root and the loaded skills.  None of them is
   for use when GORK_NO_MCP is set. */

/* Append the files of the confinement root to `resources` (MCP's resource
   objects).  Returns how many were added. */
int          gork_mcp_list(cJSON *resources);

/* The confinement root, absolute. */
const char  *gork_mcp_root(void);

/* Read one file under the confinement root: malloc'd text, NULL with
   *is_err set when it cannot be read. */
char        *gork_mcp_read(const char *path, int *is_err);

/* sampling/createMessage: run the server's messages through gork's model and
   return MCP's result object ({role, content, model, stopReason}). */
cJSON       *gork_mcp_sample(const cJSON *params);

/* The skills, for prompts/list and prompts/get. */
int          gork_skill_count(void);
const char  *gork_skill_name(int i);
const char  *gork_skill_desc(int i);
const char  *gork_skill_dir(int i);

#endif /* GORK_MCP_H */
