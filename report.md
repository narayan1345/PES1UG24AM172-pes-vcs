# PES-VCS Lab Report

Student name: Narayanan Arun  
SRN: PES1UG24AM172

## Build Notes

The lab targets Ubuntu 22.04. In this workspace I verified the implementation locally with:

```bash
make all LDFLAGS='-Wl,-stack_size -Wl,0x2000000'
```

That stack-size override was only needed for local macOS verification because the provided CLI keeps a very large `Index` struct on the process stack. The repository code and object formats remain aligned with the lab requirements.

## Screenshot Index

### Phase 1

- 1A: [test_objects output](screenshots/1A_test_objects.png)
- 1B: [object store layout](screenshots/1B_object_store.png)

### Phase 2

- 2A: [test_tree output](screenshots/2A_test_tree.png)
- 2B: [raw tree object via xxd](screenshots/2B_tree_xxd.png)

### Phase 3

- 3A: [init, add, status sequence](screenshots/3A_status_sequence.png)
- 3B: [.pes/index contents](screenshots/3B_index_contents.png)

### Phase 4

- 4A: [pes log output](screenshots/4A_pes_log.png)
- 4B: [find .pes -type f | sort](screenshots/4B_pes_files.png)
- 4C: [refs and HEAD](screenshots/4C_refs_and_head.png)

### Final

- Integration test: [full integration run](screenshots/final_integration_test.png)

## Analysis Questions

### Q5.1

To implement `pes checkout <branch>`, I would first resolve the target branch by reading `.pes/refs/heads/<branch>` to get the target commit hash. Then I would update `.pes/HEAD` so it contains `ref: refs/heads/<branch>`. Before touching the working directory, I would read the target commit object, load its root tree, and recursively materialize that tree into a target snapshot of paths, modes, and blob hashes.

The working directory must then be transformed from the current checked-out snapshot to the target snapshot. Files that exist in the current commit but not in the target commit must be removed. Files that exist in both but point to different blobs must be overwritten with the target blob contents. New files and directories must be created. The index should also be refreshed to match the checked-out tree so that the staging area reflects the new branch tip instead of stale entries from the old branch.

This operation is complex because it touches three pieces of state at once: references in `.pes/`, the index, and the working directory. It must preserve user data, detect conflicts with uncommitted changes, handle nested directories correctly, and avoid leaving the repo in a half-switched state if the process is interrupted.

### Q5.2

The index already stores the staged blob hash plus the last known `mtime` and `size` for each tracked file. To detect a dirty working tree conflict, I would compare each tracked path in the current index against the current filesystem metadata. If the file is missing, or if its `mtime` or `size` differs from the index entry, the working copy may be dirty. For higher confidence, I would re-hash the file contents and compare that hash to the blob hash stored in the index.

After that, I would compare the current branch tree and the target branch tree. A checkout conflict exists when all three are true: the working tree version differs from the index, the target branch version differs from the current branch version, and the affected path overlaps. That means the user has uncommitted local work on a file that checkout would need to overwrite, so the checkout must refuse.

### Q5.3

In a detached HEAD state, `.pes/HEAD` contains a commit hash directly instead of a symbolic reference such as `ref: refs/heads/main`. New commits still work, but each new commit advances only HEAD itself. No branch name moves forward with it, so those commits become easy to lose once the user checks out another branch or commit.

The commits are still present in the object store, so recovery is possible as long as garbage collection has not removed them. A user can recover by creating a new branch or reference that points at the detached commit chain, for example by writing the current detached commit hash into a new file under `.pes/refs/heads/feature`. Once a branch points to that commit again, the history is reachable and safe.

### Q6.1

Garbage collection can be implemented as a mark-and-sweep traversal.

In the mark phase, start from every reference under `.pes/refs/heads/` and from `HEAD` if it contains a direct commit hash. For each reachable commit, mark the commit hash, then follow its `parent` pointer if present and mark that commit too. For each commit, also mark its root tree hash. For each reachable tree, parse its entries and recursively mark child tree hashes and blob hashes. A hash set is the right data structure for this because membership checks and insertions are effectively constant time, which matters when traversing a large object graph.

In the sweep phase, walk every file under `.pes/objects/`. Convert the shard path back into the full hash, and delete any object whose hash is not present in the reachable set.

For a repository with 100,000 commits and 50 branches, the traversal usually visits close to the number of unique commits plus the trees and blobs reachable from those commits, not `100,000 * 50`, because histories overlap heavily. If the branches mostly share history, reachable commit visits are on the order of 100,000, plus however many distinct tree and blob objects exist for those snapshots.

### Q6.2

Running GC concurrently with commit creation is dangerous because commit creation is not a single atomic action. A commit operation first writes blobs and trees, then writes the commit object, and only after that updates the branch reference. During the small window before the ref update happens, the new objects may exist on disk but still be unreachable from any branch.

A race can happen like this: the commit process writes a new tree object and then a new commit object, but has not yet updated `.pes/refs/heads/main`. At the same time, GC scans from the existing refs, does not see the new commit chain as reachable, and deletes the freshly written tree or commit object. The commit process then updates the branch ref to point to an object that GC has already removed, leaving the repository corrupted.

Git avoids this with multiple protections. Real Git writes objects in ways that are safe against partial visibility, uses reflogs and other reachability roots during pruning, and does not immediately delete recently created unreachable objects. Its GC also coordinates with repository locking and grace periods so that an object created by an in-flight operation is not pruned out from under it.
