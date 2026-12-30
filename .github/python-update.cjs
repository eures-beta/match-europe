// Only the two runtime lock files can be published. No force push or merge.
const fs = require('node:fs');
const { execFileSync } = require('node:child_process');

function debianPackages(digest) {
  if (!/^sha256:[a-f0-9]{64}$/.test(digest)) {
    throw new Error('Invalid image digest');
  }
  const output = execFileSync(
    'docker',
    [
      'run',
      '--rm',
      '--platform=linux/amd64',
      '--network=none',
      '--read-only',
      '--cap-drop=ALL',
      '--security-opt=no-new-privileges',
      '--user=65534:65534',
      '--entrypoint=dpkg-query',
      `docker.io/library/python@${digest}`,
      '-W',
      '-f=${binary:Package}\\t${Version}\\n',
    ],
    { encoding: 'utf8', timeout: 45_000, stdio: ['ignore', 'pipe', 'pipe'] },
  );
  const packages = new Map();
  for (const line of output.trim().split('\n')) {
    const [name, version] = line.split('\t');
    if (!/^[a-z0-9][a-z0-9+.:\-]*$/.test(name) || !/^[0-9][a-zA-Z0-9.+:~\-]*$/.test(version)) {
      throw new Error('Invalid Debian package inventory');
    }
    packages.set(name, version);
  }
  return packages;
}

async function imageDetails(oldDigest, digest, readPackages, core) {
  const previousImage = oldDigest ? `\`${oldDigest}\`` : 'aucune';
  const lines = [
    `- Image officielle Python slim (\`.python-image-digest\`) : ${previousImage} → \`${digest}\`.`,
  ];
  if (!oldDigest) return [...lines, 'Aucune image précédente verrouillée à comparer.'];
  try {
    const before = await readPackages(oldDigest);
    const after = await readPackages(digest);
    const changes = [];
    for (const name of [...new Set([...before.keys(), ...after.keys()])].sort()) {
      const previous = before.get(name);
      const next = after.get(name);
      if (previous !== next) {
        changes.push(`- \`${name}\` : ${previous ?? 'absent'} → ${next ?? 'supprimé'}`);
      }
    }
    return [
      ...lines,
      '',
      '**Paquets Debian (linux/amd64)**',
      ...(changes.length
        ? changes
        : ['Aucun changement de version dans les paquets Debian inventoriés.']),
    ];
  } catch {
    core.warning('Comparaison des paquets Debian indisponible');
    return [
      ...lines,
      'Comparaison des paquets Debian indisponible. Les changements de paquets restent à vérifier.',
    ];
  }
}

module.exports = async function propose({
  github,
  context,
  core,
  readFile = fs.readFileSync,
  readPackages = debianPackages,
  checkoutSha = execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim(),
}) {
  const repo = context.repo;
  const files = ['.python-version', '.python-image-digest'];
  const version = readFile(files[0], 'utf8').trim();
  const digest = readFile(files[1], 'utf8').trim();
  if (!/^3\.\d+(\.\d+)?$/.test(version) || !/^sha256:[a-f0-9]{64}$/.test(digest)) {
    throw new Error('Invalid runtime lock files');
  }
  const { data: base } = await github.rest.repos.getCommit({ ...repo, ref: 'main' });
  if (base.sha !== checkoutSha) {
    throw new Error('Main advanced during the check; retry the workflow');
  }
  const previous = await github.rest.repos.getContent({
    ...repo,
    path: files[0],
    ref: base.sha,
  });
  const oldVersion = Buffer.from(previous.data.content, 'base64').toString().trim();
  const previousDigest = await github.rest.repos.getContent({
    ...repo,
    path: files[1],
    ref: base.sha,
  });
  const oldDigest = Buffer.from(previousDigest.data.content, 'base64').toString().trim();
  const compareVersions = (left, right) => {
    const a = left.split('.').map(Number);
    const b = right.split('.').map(Number);
    for (let i = 0; i < Math.max(a.length, b.length); i++) {
      const difference = (a[i] ?? 0) - (b[i] ?? 0);
      if (difference) return difference;
    }
    return 0;
  };
  if (compareVersions(version, oldVersion) < 0) {
    throw new Error('Main advanced during the check; refusing a downgrade');
  }
  if (version === oldVersion && digest === oldDigest) {
    core.info(`Python ${version}: no update`);
    return;
  }
  const versionChanged = version !== oldVersion;
  const imageChanged = digest !== oldDigest;
  const title = versionChanged
    ? `Mettre à jour CPython de ${oldVersion} vers ${version}${imageChanged ? ' et son image Docker' : ''}`
    : `Mettre à jour l’image Docker de Python ${version}`;
  const branch = `automation/python-runtime-${version}-${digest.slice(7, 19)}`;
  let existing;
  try {
    existing = await github.rest.git.getRef({ ...repo, ref: `heads/${branch}` });
  } catch (error) {
    if (error.status !== 404) throw error;
  }
  if (!existing) {
    const { data: tree } = await github.rest.git.createTree({
      ...repo,
      base_tree: base.commit.tree.sha,
      tree: files.map((path) => ({
        path,
        mode: '100644',
        type: 'blob',
        content: readFile(path, 'utf8'),
      })),
    });
    const { data: commit } = await github.rest.git.createCommit({
      ...repo,
      message: title,
      tree: tree.sha,
      parents: [base.sha],
    });
    await github.rest.git.createRef({ ...repo, ref: `refs/heads/${branch}`, sha: commit.sha });
  }
  const { data: prs } = await github.rest.pulls.list({
    ...repo,
    state: 'open',
    head: `${repo.owner}:${branch}`,
  });
  let pr = prs[0];
  if (!pr) {
    const result = await github.rest.pulls.create({
      ...repo,
      base: 'main',
      head: branch,
      title,
      body: [
        '## :busts_in_silhouette: Qui ?',
        'Équipe technique chargée de la CI et du banc Docker.',
        '## :sparkles: Quoi ?',
        versionChanged
          ? `- CPython (\`.python-version\`) : ${oldVersion} → ${version}.`
          : `- CPython reste en version ${version}.`,
        ...(imageChanged
          ? [(await imageDetails(oldDigest, digest, readPackages, core)).join('\n')]
          : []),
        '## :thinking: Pourquoi ?',
        'Maintenir le runtime Python et son image système sans vérification manuelle des versions.',
        '## :cake: Comment ?',
        'Le verrou de version alimente les installations et la CI. Le verrou d’image désigne l’image du banc Docker.',
        '## :seedling: Quels modèles Django sont créés ?',
        'Aucun.',
        '## :hammer_and_wrench: Quels modèles Django sont modifiés ?',
        'Aucun. Aucune migration.',
        '## :floppy_disk: Quelles nouvelles données sont sauvegardées en base de données ?',
        'Aucune.',
        '## :new: Quelles applications Django sont créées ?',
        'Aucune.',
        '## :jigsaw: Quelles applications Django sont modifiées ?',
        'Aucune modification du code métier.',
        '## :desert_island: Comment tester ?',
        'Les contrôles habituels sont lancés explicitement sur cette branche : PostgreSQL, HTTP sous 256 Mio, qualité et traductions.',
        'Consulter leurs résultats avant fusion. Aucune fusion ni mise en production automatique.',
        '## :rotating_light: À vérifier',
        'La branche mineure figure dans la liste officielle Clever Cloud au moment du contrôle. Vérifier encore la version corrective exacte dans une recette et la disponibilité sur les postes locaux avant fusion.',
        'Sources : tags officiels python/cpython, liste officielle des versions Python Clever Cloud et image officielle library/python.',
      ].join('\n\n'),
    });
    pr = result.data;
    await github.rest.issues.addAssignees({
      ...repo,
      issue_number: pr.number,
      assignees: ['dejafait'],
    });
    await github.rest.pulls.requestReviewers({
      ...repo,
      pull_number: pr.number,
      reviewers: ['dejafait'],
    });
  }
  core.info(pr.html_url);
  // GITHUB_TOKEN pushes do not reliably start the normal push/PR workflows.
  // Explicit dispatches use the candidate branch and read-only validation jobs.
  for (const workflow_id of [
    'ready-for-production-check.yml',
    'black.yml',
    'templates.yml',
    'javascript.yml',
  ]) {
    await github.rest.actions.createWorkflowDispatch({ ...repo, workflow_id, ref: branch });
  }
};
