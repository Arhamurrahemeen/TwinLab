package com.omnitex.twinlab.ui.twin

import android.view.MotionEvent
import androidx.activity.ComponentActivity
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import com.google.android.filament.Engine
import com.google.android.filament.Renderer
import com.google.android.filament.View
import io.github.sceneview.SceneView
import io.github.sceneview.collision.CollisionSystem
import io.github.sceneview.collision.HitResult
import io.github.sceneview.environment.Environment
import io.github.sceneview.gesture.GestureDetector
import io.github.sceneview.loaders.EnvironmentLoader
import io.github.sceneview.loaders.MaterialLoader
import io.github.sceneview.loaders.ModelLoader
import io.github.sceneview.node.CameraNode
import io.github.sceneview.node.LightNode
import io.github.sceneview.node.Node
import io.github.sceneview.node.ViewNode2
import io.github.sceneview.rememberCollisionSystem
import io.github.sceneview.rememberEnvironment
import io.github.sceneview.rememberEnvironmentLoader
import io.github.sceneview.rememberMainLightNode
import io.github.sceneview.rememberMaterialLoader
import io.github.sceneview.rememberModelLoader
import io.github.sceneview.rememberNodes
import io.github.sceneview.rememberRenderer
import io.github.sceneview.rememberView
import com.google.android.filament.utils.Manipulator
import com.google.android.filament.Scene as FilamentScene
import io.github.sceneview.rememberCameraNode
import io.github.sceneview.rememberOnGestureListener
import io.github.sceneview.rememberScene

/**
 * SceneView 2.2.1's `Scene`, copied with ONE change: `AndroidView(onReset = {})` is gone.
 *
 * Why: the stock composable passes `onReset`, which makes `AndroidView` reusable. In a LazyColumn a
 * row that scrolls off is deactivated, so `rememberView` / `rememberScene` / the model nodes free their
 * Filament objects, but Compose keeps the old `SceneView` for reuse. When a row comes back, `factory`
 * is not run again and `update` does `sceneView.scene = scene` on the stale SceneView, whose Filament
 * `View` is already destroyed: "IllegalStateException: Calling method on destroyed View" (Java), or a
 * null deref in libgltfio when its child nodes are swapped (native SIGSEGV). Without `onReset` the
 * view is rebuilt from `factory` on every activation, so it always owns live Filament objects.
 *
 * Re-check against upstream when SceneView is upgraded; drop this file if `Scene` stops opting in.
 */
@Composable
fun NonReusableScene(
    modifier: Modifier = Modifier,
    engine: Engine,
    modelLoader: ModelLoader = rememberModelLoader(engine),
    materialLoader: MaterialLoader = rememberMaterialLoader(engine),
    environmentLoader: EnvironmentLoader = rememberEnvironmentLoader(engine),
    view: View = rememberView(engine),
    isOpaque: Boolean = true,
    renderer: Renderer = rememberRenderer(engine),
    scene: FilamentScene = rememberScene(engine),
    environment: Environment = rememberEnvironment(environmentLoader, isOpaque = isOpaque),
    mainLightNode: LightNode? = rememberMainLightNode(engine),
    cameraNode: CameraNode = rememberCameraNode(engine),
    childNodes: List<Node> = rememberNodes(),
    collisionSystem: CollisionSystem = rememberCollisionSystem(view),
    cameraManipulator: Manipulator? = null,
    viewNodeWindowManager: ViewNode2.WindowManager? = null,
    onGestureListener: GestureDetector.OnGestureListener? = rememberOnGestureListener(),
    onTouchEvent: ((e: MotionEvent, hitResult: HitResult?) -> Boolean)? = null,
    activity: ComponentActivity? = LocalContext.current as? ComponentActivity,
    lifecycle: Lifecycle = LocalLifecycleOwner.current.lifecycle,
    onFrame: ((frameTimeNanos: Long) -> Unit)? = null,
) {
    AndroidView(
        modifier = modifier,
        factory = { context ->
            SceneView(
                context,
                null,
                0,
                0,
                engine,
                modelLoader,
                materialLoader,
                environmentLoader,
                scene,
                view,
                renderer,
                cameraNode,
                mainLightNode,
                environment,
                isOpaque,
                collisionSystem,
                cameraManipulator,
                viewNodeWindowManager,
                onGestureListener,
                onTouchEvent,
                activity,
                lifecycle,
            )
        },
        update = { sceneView ->
            sceneView.scene = scene
            sceneView.environment = environment
            sceneView.mainLightNode = mainLightNode
            sceneView.setCameraNode(cameraNode)
            sceneView.childNodes = childNodes
            sceneView.cameraManipulator = cameraManipulator
            sceneView.viewNodeWindowManager = viewNodeWindowManager
            sceneView.onGestureListener = onGestureListener
            sceneView.onTouchEvent = onTouchEvent
            sceneView.onFrame = onFrame
        },
        // No onReset: this view must not be reused. See the class comment.
        onRelease = { sceneView -> sceneView.destroy() },
    )
}
