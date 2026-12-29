module.exports = {
	// Conventional Commits pattern, written here so that no extra package is needed.
	parserPreset: {
		parserOpts: {
			headerPattern: /^(\w*)(?:\((.*)\))?!?: (.*)$/,
			headerCorrespondence: ["type", "scope", "subject"],
		},
	},
	rules: {
		"subject-empty": [2, "never"],
		"type-case": [2, "always", "lower-case"],
		"type-empty": [2, "never"],
		"type-enum": [
			2,
			"always",
			[
				"build",
				"chore",
				"ci",
				"docs",
				"feat",
				"fix",
				"perf",
				"refactor",
				"revert",
				"style",
				"test",
			],
		],
	},
};
