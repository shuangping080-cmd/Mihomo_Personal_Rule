function main(config) {
  const clone = x => JSON.parse(JSON.stringify(x));
  const nodes = config.proxies || [];
  const proxyProviders = config["proxy-providers"] || {};
  if (!nodes.length && !Object.keys(proxyProviders).length) throw new Error("No proxy nodes or providers in active subscription");
  const groups = clone(GROUPS);
  const original = new Map((config["proxy-groups"] || []).map(g => [g.name, g]));
  const names = new Set(groups.map(g => g.name));
  const nodeNames = new Set();
  for (const node of nodes) {
    if (nodeNames.has(node.name) || names.has(node.name)) throw new Error("Duplicate or reserved proxy name: " + node.name);
    nodeNames.add(node.name);
  }
  const required = new Set();
  function retain(name) {
    if (!name || required.has(name)) return;
    if (names.has(name)) {
      if (original.has(name)) throw new Error("Original dependency conflicts with personal group: " + name);
      return;
    }
    if (!original.has(name)) return;
    if (nodeNames.has(name)) throw new Error("Original group conflicts with node: " + name);
    required.add(name);
    const g = original.get(name);
    for (const member of g.proxies || []) retain(member);
    retain(g["dialer-proxy"]);
  }
  for (const node of nodes) retain(node["dialer-proxy"]);
  for (const provider of Object.values(proxyProviders)) {
    retain(provider.proxy);
    retain((provider.override || {})["dialer-proxy"]);
  }
  const retainedProviders = {};
  const oldProviders = config["rule-providers"] || {};
  // Preserve TUN settings and only their explicitly referenced rule sets.
  for (const key of ["route-address-set", "route-exclude-address-set"]) {
    for (const name of (config.tun || {})[key] || []) {
      if (Object.prototype.hasOwnProperty.call(PROVIDERS, name)) {
        if (oldProviders[name]) throw new Error("TUN rule provider name conflict: " + name);
      } else if (oldProviders[name]) {
        retainedProviders[name] = oldProviders[name];
        retain(oldProviders[name].proxy);
      } else throw new Error("Missing TUN rule provider: " + name);
    }
  }
  for (const name of required) groups.push({...original.get(name), hidden: true});
  config["proxy-groups"] = groups;
  config["rule-providers"] = {...retainedProviders, ...clone(PROVIDERS)};
  config.rules = RULES.slice();
  config.dns = clone(DNS);
  // Sub-rules are replaced with the personal routing policy.
  delete config["sub-rules"];
  config.mode = "rule";
  return config;
}
