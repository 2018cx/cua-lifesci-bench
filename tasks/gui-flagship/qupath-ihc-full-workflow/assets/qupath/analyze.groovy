import qupath.lib.scripting.QP
import qupath.lib.objects.classes.PathClassFactory
import qupath.lib.color.ColorDeconvolutionStains
import qupath.lib.images.ImageData
import qupath.lib.io.PathIO
import static qupath.lib.scripting.QP.*

def entry = getProjectEntry()
def name = entry.getImageName()
if ((entry.getMetadata().get('QC_Status') ?: 'pass') == 'fail') {
    println('SKIP_QC_FAIL ' + name)
    return
}
setImageType(ImageData.ImageType.BRIGHTFIELD_H_DAB)
getCurrentImageData().setColorDeconvolutionStains(
    ColorDeconvolutionStains.makeDefaultColorDeconvolutionStains(
        ColorDeconvolutionStains.DefaultColorDeconvolutionStains.H_DAB))
runPlugin('qupath.imagej.detect.tissue.SimpleTissueDetection2',
    threshold: 235, requestedPixelSizeMicrons: 4.0, minAreaMicrons: 2000.0,
    maxHoleAreaMicrons: 300.0, darkBackground: false, smoothImage: true,
    medianCleanup: true, dilateBoundaries: false, smoothCoordinates: true,
    excludeOnBoundary: false, singleAnnotation: true)
def tissueClass = PathClassFactory.getPathClass('Tissue')
def anns = getAnnotationObjects()
anns.each { it.setPathClass(tissueClass) }
selectAnnotations()
resolveHierarchy()
runPlugin('qupath.imagej.detect.cells.WatershedCellDetection',
    detectionImageBrightfield: 'Optical density sum',
    requestedPixelSizeMicrons: 0.5, backgroundRadiusMicrons: 8.0,
    medianRadiusMicrons: 0.0, sigmaMicrons: 1.5,
    minAreaMicrons: 10.0, maxAreaMicrons: 400.0,
    threshold: 0.1, maxBackground: 2.0, excludeDAB: false,
    cellExpansionMicrons: 5.0, includeNuclei: true,
    smoothBoundaries: true, makeMeasurements: true)
def posClass = PathClassFactory.getPathClass('Positive')
def negClass = PathClassFactory.getPathClass('Negative')
def cells = getCellObjects()
int npos = 0
cells.each { c ->
    double dab = c.getMeasurementList().get('Nucleus: DAB OD mean')
    if (dab >= 0.30) { c.setPathClass(posClass); npos++ } else { c.setPathClass(negClass) }
}
resolveHierarchy()
def geoDir = new File('/home/cua/out/exports/geojson')
geoDir.mkdirs()
PathIO.exportObjectsAsGeoJSON(new File(geoDir, name + '.geojson'),
    getAnnotationObjects() + getCellObjects(), PathIO.GeoJsonExportOptions.FEATURE_COLLECTION)
double area = anns ? anns[0].getROI().getArea() * 0.25 : 0.0
println('RESULT ' + name + ' area=' + area + ' cells=' + cells.size() + ' pos=' + npos + ' neg=' + (cells.size()-npos))
