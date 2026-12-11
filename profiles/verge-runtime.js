function main(config) {
  if (!(Array.isArray(config.proxies) && config.proxies.length) && !Object.keys(config["proxy-providers"] || {}).length) {
    throw new Error("No proxy nodes or providers in active subscription");
  }
  const groups = JSON.parse(JSON.stringify(GROUPS));
  const original = config["proxy-groups"] || [];
  const old = new Map(original.map(g => [g.name, g]));
  const names = new Set(groups.map(g => g.name));
  const nodes = new Set();
  for (const node of config.proxies || []) {
    if (nodes.has(node.name) || names.has(node.name)) throw new Error("Duplicate or reserved proxy name: " + node.name);
    nodes.add(node.name);
  }
  const required = new Set();
  function retain(name) {
    if (!name || required.has(name)) return;
    if (names.has(name)) {
      if (old.has(name)) throw new Error("Original dialer group conflicts with personal group: " + name);
      return;
    }
    if (!old.has(name)) return;
    if (nodes.has(name)) throw new Error("Original group conflicts with node: " + name);
    required.add(name);
    const group = old.get(name);
    for (const member of group.proxies || []) retain(member);
    retain(group["dialer-proxy"]);
  }
  for (const node of config.proxies || []) retain(node["dialer-proxy"]);
  for (const provider of Object.values(config["proxy-providers"] || {})) {
    retain(provider.proxy);
    retain((provider.override || {})["dialer-proxy"]);
  }
  for (const name of required) groups.push(old.get(name));
  config["proxy-groups"] = groups;
  config["rule-providers"] = JSON.parse(JSON.stringify(PROVIDERS));
  config.rules = RULES.slice();
  config.mode = "rule";
  return config;
}
